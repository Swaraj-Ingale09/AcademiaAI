"""Collaboration integrity engine (plan feature #6 — Real-Time
Collaboration).

The project has no WebSocket infrastructure (no Django Channels), so the
collaboration layer is a REST integrity engine: sessions are stored in
the database, clients poll a cheap idempotent snapshot, and every
snapshot carries a ``polling`` descriptor documenting the transport
contract (a future WS transport can emit the same payload).

What every snapshot (``analyze``) computes, deterministically and fully
offline (no LLM, no quota, no external HTTP):

  * ``contributors``           — per-user word counts and contribution
                                 percentages of the shared document.
  * ``integrity``              — shared document scores via the offline
                                 PIA engine (predicted similarity risk +
                                 AI likelihood + early warning).
  * ``conflicts``              — pairwise duplication detection: two
                                 contributors whose text is >= 60%
                                 similar (>= 10 words each) look like
                                 copy-pasted writing, not parallel work.
  * ``risk_indicators``        — live risk flags (AI likelihood,
                                 similarity risk, missing citations,
                                 uneven contribution, single author).
  * ``citation_suggestions``   — claim sentences carrying no in-text
                                 citation ("research shows ..." with no
                                 (Author, Year)).

Bounds: contributions are capped (chars per edit, edits per session,
total session chars) by the view; the engine itself is total — empty
documents, hostile unicode and zero contributors never raise and never
produce NaN/Inf.
"""

import difflib
import logging
import re

logger = logging.getLogger("apps")

# Document-level integrity thresholds.
AI_ELEVATED = 50.0
AI_HIGH = 70.0
SIMILARITY_ELEVATED = 60.0
SIMILARITY_HIGH = 80.0
CITATION_MIN_WORDS = 100
UNEVEN_SHARE = 80.0
SINGLE_AUTHOR_MIN_WORDS = 200

# Conflict detection.
CONFLICT_MIN_WORDS = 10
CONFLICT_THRESHOLD = 60.0
CONFLICT_SAMPLE_WORDS = 400      # per contributor, bounds matcher cost
MAX_CONFLICT_USERS = 12          # C(12,2) = 66 pairs — bounded work

MAX_CITATION_SUGGESTIONS = 5
SENTENCE_MAX_CHARS = 160

POLL_INTERVAL_MS = 5000
POLLING = {
    "transport": "rest",
    "interval_ms": POLL_INTERVAL_MS,
    "note": (
        "Poll GET /api/plagiarism/collab/sessions/<id>/ every "
        f"{POLL_INTERVAL_MS}ms; the payload is the canonical snapshot "
        "and is also what a WebSocket push would emit."
    ),
}

WORD_RE = re.compile(r"\S+")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n{2,}")

# Empirical claims that need attribution.
CLAIM_RE = re.compile(
    r"\b(?:"
    r"research shows|research indicates|research suggests|"
    r"studies (?:show|shows|prove|proves|indicate|indicates|suggest|"
    r"suggests|demonstrate|demonstrates|confirm|confirms)|"
    r"evidence suggests|evidence shows|evidence indicates|"
    r"it is (?:widely )?known|it has been (?:shown|proven|demonstrated|"
    r"established)|"
    r"experts (?:believe|argue|claim|maintain|agree)|"
    r"scholars (?:argue|believe|contend)|"
    r"data (?:shows|indicates|confirms|demonstrates)|"
    r"(?:recent|numerous|several|many) studies|"
    r"the literature (?:shows|suggests|indicates)"
    r")\b",
    re.IGNORECASE,
)

# In-text citation shapes: (Smith, 2020) / (Smith, 2020a; Lee, 2019) / [12]
CITATION_RE = re.compile(
    r"\((?:[^()]{0,120}?(?:19|20)\d{2}[a-z]?[^()]{0,120}?)\)"
    r"|\[\s*\d{1,3}(?:\s*[-,]\s*\d{1,3})*\s*\]"
)

QUOTE_RE = re.compile(r'["\u201c][^"\u201d]{8,}["\u201d]')


def words(text: str) -> list:
    """Whitespace tokens; total on hostile input."""
    if not isinstance(text, str):
        return []
    return WORD_RE.findall(text)


def word_count(text: str) -> int:
    return len(words(text))


def document_text(contributions) -> str:
    """Append-only document: contributions joined in sequence order."""
    if not isinstance(contributions, (list, tuple)):
        return ""
    parts = [
        c.text for c in contributions
        if isinstance(getattr(c, "text", None), str) and c.text
    ]
    return "\n\n".join(parts)


def contribution_shares(contributions) -> list:
    """Per-user word counts and percentages (desc by share).

    Percentages are rounded to 1 decimal; an empty document yields an
    empty list (no division by zero). Total on hostile input.
    """
    if not isinstance(contributions, (list, tuple)):
        return []
    totals: dict = {}
    for contribution in contributions:
        key = getattr(contribution, "user_id", None)
        bucket = totals.setdefault(key, {"user_id": key, "words": 0})
        bucket["words"] += word_count(getattr(contribution, "text", ""))

    total = sum(entry["words"] for entry in totals.values())
    shares = []
    for entry in totals.values():
        percent = (
            round(100.0 * entry["words"] / total, 1) if total else 0.0
        )
        shares.append({**entry, "percent": percent})
    shares.sort(key=lambda s: (-s["percent"], s["user_id"] or 0))
    return shares


def _sample(text: str) -> list:
    """Capped word sample for pairwise comparison (bounds runtime)."""
    return words(text)[:CONFLICT_SAMPLE_WORDS]


def pairwise_conflicts(user_texts: dict) -> list:
    """Duplication between contributors (copy-paste, not parallel work).

    ``user_texts`` maps user_id -> their concatenated contribution text.
    Total: caps the user count and sample size; never raises.
    """
    if not isinstance(user_texts, dict):
        return []
    items = [
        (uid, _sample(text))
        for uid, text in user_texts.items()
        if word_count(text) >= CONFLICT_MIN_WORDS
    ][:MAX_CONFLICT_USERS]
    items.sort(key=lambda pair: pair[0] or 0)

    conflicts = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            user_a, text_a = items[i]
            user_b, text_b = items[j]
            if not text_a or not text_b:
                continue
            ratio = difflib.SequenceMatcher(
                None, text_a, text_b, autojunk=False
            ).ratio()
            overlap = round(100.0 * ratio, 1)
            if overlap >= CONFLICT_THRESHOLD:
                conflicts.append({
                    "user_a": user_a,
                    "user_b": user_b,
                    "overlap": overlap,
                    "reason": (
                        f"Contributors {user_a} and {user_b} share "
                        f"{overlap:.0f}% identical wording — this looks "
                        "like duplicated or copy-pasted writing rather "
                        "than independently written sections."
                    ),
                })
    conflicts.sort(key=lambda c: -c["overlap"])
    return conflicts


def citation_suggestions(text: str) -> list:
    """Claim sentences with no citation or quotation — capped, total."""
    if not isinstance(text, str) or not text.strip():
        return []
    suggestions = []
    for sentence in SENTENCE_SPLIT_RE.split(text):
        cleaned = re.sub(r"\s+", " ", sentence).strip()
        if not cleaned or not CLAIM_RE.search(cleaned):
            continue
        if CITATION_RE.search(cleaned) or QUOTE_RE.search(cleaned):
            continue
        suggestions.append({
            "sentence": (
                cleaned[:SENTENCE_MAX_CHARS]
                + ("..." if len(cleaned) > SENTENCE_MAX_CHARS else "")
            ),
            "reason": (
                "This sentence states an empirical claim but has no "
                "in-text citation — attribute it (Author, Year) or put "
                "the borrowed wording in quotes."
            ),
        })
        if len(suggestions) >= MAX_CITATION_SUGGESTIONS:
            break
    return suggestions


def risk_indicators(*, ai_score: float, similarity_risk: float,
                    text: str, shares: list) -> list:
    """Live risk flags for the shared document (only noteworthy ones)."""
    if not isinstance(shares, (list, tuple)):
        shares = []
    indicators = []
    total_words = word_count(text)
    citation_count = len(CITATION_RE.findall(text)) if text else 0

    if ai_score >= AI_HIGH:
        level, note = "high", (
            f"The shared document scores {ai_score:.0f}/100 on AI "
            "detection — high risk of being flagged as machine-written."
        )
    elif ai_score >= AI_ELEVATED:
        level, note = "elevated", (
            f"The shared document scores {ai_score:.0f}/100 on AI "
            "detection — worth humanising before submission."
        )
    else:
        level = None
    if level:
        indicators.append({"indicator": "ai_likelihood", "level": level,
                           "note": note})

    if similarity_risk >= SIMILARITY_HIGH:
        level, note = "high", (
            f"Predicted similarity risk is {similarity_risk:.0f}/100 — "
            "run a full scan before submitting."
        )
    elif similarity_risk >= SIMILARITY_ELEVATED:
        level, note = "elevated", (
            f"Predicted similarity risk is {similarity_risk:.0f}/100 — "
            "review attribution across the shared sections."
        )
    else:
        level = None
    if level:
        indicators.append({"indicator": "similarity_risk", "level": level,
                           "note": note})

    if total_words >= CITATION_MIN_WORDS and citation_count == 0:
        indicators.append({
            "indicator": "missing_citations",
            "level": "elevated",
            "note": (
                f"The {total_words}-word shared document contains no "
                "in-text citations at all — borrowed ideas must be "
                "attributed."
            ),
        })

    if len(shares) >= 2 and shares[0]["percent"] >= UNEVEN_SHARE:
        indicators.append({
            "indicator": "uneven_contribution",
            "level": "info",
            "note": (
                f"{shares[0]['percent']:.0f}% of the document comes from "
                "one contributor — contribution attribution will look "
                "unbalanced if reviewed."
            ),
        })

    if len(shares) == 1 and total_words >= SINGLE_AUTHOR_MIN_WORDS:
        indicators.append({
            "indicator": "single_author",
            "level": "info",
            "note": (
                f"All {total_words} words were written by a single "
                "contributor despite this being a collaboration session."
            ),
        })

    return indicators


def shared_integrity(text: str) -> dict:
    """Offline shared-document scores via the PIA engine.

    An EMPTY document reports zeros with engine ``empty`` — a brand-new
    session must not flash an early warning.
    """
    total_words = word_count(text)
    if total_words == 0:
        return {
            "engine": "empty",
            "word_count": 0,
            "similarity_risk": 0.0,
            "ai_score": 0.0,
            "early_warning": False,
            "warning_reasons": [],
        }
    # user=None keeps the snapshot pure-offline (no peer/training lookups).
    from ml.pia import predict
    result = predict(text, user=None)
    return {
        "engine": result["model"],
        "word_count": total_words,
        "similarity_risk": result["predicted_similarity"],
        "ai_score": result["predicted_ai"],
        "early_warning": result["early_warning"],
        "warning_reasons": list(result["warning_reasons"]),
    }


def analyze(session, contributions, username_for) -> dict:
    """Full collaboration snapshot. Total; never raises.

    ``username_for(user_id) -> str`` resolves display names without the
    engine touching the user table itself. Total; never raises.
    """
    if not isinstance(contributions, (list, tuple)):
        contributions = []
    text = document_text(contributions)
    shares = contribution_shares(contributions)

    user_texts: dict = {}
    for contribution in contributions:
        uid = getattr(contribution, "user_id", None)
        user_texts[uid] = user_texts.get(uid, "") + (
            "\n" + contribution.text
            if isinstance(getattr(contribution, "text", None), str)
            else ""
        )

    integrity = shared_integrity(text)
    conflicts = pairwise_conflicts(user_texts)
    for conflict in conflicts:
        conflict["user_a_name"] = username_for(conflict["user_a"])
        conflict["user_b_name"] = username_for(conflict["user_b"])

    for share in shares:
        share["username"] = username_for(share["user_id"])

    return {
        "success": True,
        "session": {
            "id": session.id,
            "title": session.title,
            "join_code": session.join_code,
            "created_by": session.created_by_id,
            "created_at": session.created_at.isoformat(),
            "updated_at": session.updated_at.isoformat(),
            "contribution_count": len(contributions),
        },
        "contributors": shares,
        "integrity": integrity,
        "conflicts": conflicts,
        "risk_indicators": risk_indicators(
            ai_score=integrity["ai_score"],
            similarity_risk=integrity["similarity_risk"],
            text=text,
            shares=shares,
        ),
        "citation_suggestions": citation_suggestions(text),
        "polling": dict(POLLING),
    }


def validate_contribution(text, *, total_chars: int, contribution_count: int,
                          max_chars: int, max_total_chars: int,
                          max_contributions: int, min_words: int = 1):
    """Contribution guards shared by the view. Returns error or None."""
    if not isinstance(text, str):
        return "text must be a string."
    if len(text) > max_chars:
        return (
            f"Contribution too long. Maximum is {max_chars:,} characters "
            "per edit."
        )
    if word_count(text) < min_words:
        plural = "" if min_words == 1 else "s"
        return (
            f"Contribution must contain at least {min_words} word{plural}."
        )
    if contribution_count >= max_contributions:
        return (
            f"This session already has {max_contributions} contributions "
            "— start a new session."
        )
    if total_chars + len(text) > max_total_chars:
        return (
            f"The shared document is capped at "
            f"{max_total_chars:,} characters."
        )
    return None
