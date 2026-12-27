"""Ethical AI-Augmented Writing Assistant — "Safe Suggest"
(ultimate-feature-enhancement-plan #7).

Improves the student's OWN text (grammar, clarity, flow, concision,
academic tone) and only ships a suggestion that passes a two-leg
verification:

  1. ``ai_score``        — offline AIDetector score of the SUGGESTION.
                           Must be <= the user's risk threshold, otherwise
                           the suggestion would itself be flagged.
  2. ``preserved_ratio`` — fraction of the original wording retained.
                           Keeps the output anchored to the student's own
                           writing (>= MIN_PRESERVED_RATIO), so nothing
                           ghost-written — and therefore nothing externally
                           borrowed — can enter the text.

Flow (``suggest``), bounded at MAX_ROUNDS verifications:

  round 1  LLM suggests            -> verify -> safe? ship it
  round 2  LLM repairs the flagged suggestion (humanisation prompt)
                                      -> verify -> safe? ship it
  round 3  deterministic template rewrite of the ORIGINAL text
                                      -> verify -> safe? ship it
  else     REFUSE: ``accepted=False`` with the risk metrics — never a
           silent, unverified suggestion (the plan's option (a)).

Every LLM failure (quota, network, exception, empty or unparseable
output) degrades to the deterministic template engine, so the endpoint
always answers. ``SAFE_SUGGEST_ENGINE`` env: ``auto`` (default) |
``llm`` | ``template`` (``template`` never touches the LLM).

The response carries an ``audit`` trail — every verification step with
its engine, scores and verdict — the plan's "audit trail of all AI
assistance".
"""

import logging
import math
import os
import re

logger = logging.getLogger("apps")

MIN_SUGGEST_WORDS = 10
MAX_SUGGEST_CHARS = 20_000
MIN_PRESERVED_RATIO = 0.60
MAX_ROUNDS = 3
DEFAULT_RISK_THRESHOLD = 50.0

VALID_ENGINES = ("auto", "llm", "template")
VALID_GOALS = ("all", "grammar", "clarity", "conciseness",
               "academic_tone", "flow")

_FENCE_RE = re.compile(r"^```[a-zA-Z]*\s*|\s*```$", re.MULTILINE)
_LABEL_RE = re.compile(
    r"^(?:improved|revised|corrected|polished|suggestion|here(?:'s| is)"
    r"(?: the)?(?: improved| revised| corrected)?(?: text| version)?)"
    r"\s*:\s*",
    re.IGNORECASE,
)
_SENTENCE_CAP_RE = re.compile(r"([.!?]\s+)([a-z])")

# Normalisation applied to BOTH sides of the preservation comparison so
# meaning-safe template rewrites (don't -> do not) don't count as
# "losing" the original wording.
_COMPARE_RULES = (
    (re.compile(r"\bcan't\b", re.I), "cannot"),
    (re.compile(r"\bwon't\b", re.I), "will not"),
    (re.compile(r"\bdon't\b", re.I), "do not"),
    (re.compile(r"\bisn't\b", re.I), "is not"),
    (re.compile(r"\baren't\b", re.I), "are not"),
    (re.compile(r"\bwasn't\b", re.I), "was not"),
    (re.compile(r"\bit's\b", re.I), "it is"),
    (re.compile(r"\bthey're\b", re.I), "they are"),
    (re.compile(r"\bwe're\b", re.I), "we are"),
    (re.compile(r"\bi'm\b", re.I), "i am"),
)

SYSTEM_PROMPT = (
    "You are an ethical academic writing assistant. You improve a "
    "student's OWN text — grammar, clarity, flow, concision and academic "
    "tone — without changing its meaning, arguments, citations or "
    "technical terms. You never write content for them: at least 60% of "
    "the original wording must remain. Output ONLY the improved text: no "
    "preamble, no explanations, no markdown, no quotation marks around "
    "it."
)

REPAIR_SYSTEM_PROMPT = (
    "You are an ethical academic writing assistant. Your previous "
    "suggestion was flagged as machine-generated, so you must repair it. "
    "Rewrite it as natural individual student writing: varied sentence "
    "lengths, everyday academic phrasing, no stock AI transitions "
    "(moreover, furthermore, tapestry, paradigm shift, crucial role). "
    "Still preserve the meaning and at least 60% of the original "
    "wording. Output ONLY the repaired text — no preamble, no quotes."
)

# Deterministic, meaning-safe rewrites for the offline template engine.
_TEMPLATE_RULES = (
    (re.compile(r"  +"), " "),
    (re.compile(r"\s+([,.;:!?])"), r"\1"),
    (re.compile(r"\bcan't\b", re.I), "cannot"),
    (re.compile(r"\bwon't\b", re.I), "will not"),
    (re.compile(r"\bdon't\b", re.I), "do not"),
    (re.compile(r"\bisn't\b", re.I), "is not"),
    (re.compile(r"\baren't\b", re.I), "are not"),
    (re.compile(r"\bwasn't\b", re.I), "was not"),
    (re.compile(r"\bwere'n't\b", re.I), "were not"),
    (re.compile(r"\bit's\b", re.I), "it is"),
    (re.compile(r"\bthey're\b", re.I), "they are"),
    (re.compile(r"\bwe're\b", re.I), "we are"),
    (re.compile(r"\ba lot of\b", re.I), "many"),
    (re.compile(r"\bin order to\b", re.I), "to"),
    (re.compile(r"\bdue to the fact that\b", re.I), "because"),
    (re.compile(r"\bat this point in time\b", re.I), "currently"),
    (re.compile(r"\bvery unique\b", re.I), "unique"),
)


def engine() -> str:
    """Resolved engine (env ``SAFE_SUGGEST_ENGINE``, default ``auto``)."""
    value = str(os.environ.get("SAFE_SUGGEST_ENGINE", "auto")).strip().lower()
    return value if value in VALID_ENGINES else "auto"


def resolve_goal(goal) -> str:
    if isinstance(goal, str) and goal.strip().lower() in VALID_GOALS:
        return goal.strip().lower()
    return "all"


def resolve_threshold(value=None) -> float:
    """User-opted risk threshold, clamped to 0-100 (default 50)."""
    default = DEFAULT_RISK_THRESHOLD
    raw_default = os.environ.get("SAFE_SUGGEST_RISK_THRESHOLD")
    if raw_default is not None:
        try:
            parsed = float(raw_default)
            if math.isfinite(parsed) and 0.0 <= parsed <= 100.0:
                default = parsed
        except (TypeError, ValueError):
            pass

    if value is None or isinstance(value, bool):
        return default
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(parsed):
        return default
    return max(0.0, min(100.0, parsed))


# ---------------------------------------------------------------------------
# Verification (the two-leg guarantee)
# ---------------------------------------------------------------------------

def clip_score(value) -> float:
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 100.0          # unparseable score: assume UNSAFE
    if not math.isfinite(value):
        return 100.0
    return max(0.0, min(100.0, value))


def ai_score(text: str) -> float:
    """Offline AI-likelihood of ``text`` (0-100).

    A detector failure must NOT read as "safe": it returns 100.0 so the
    verification path refuses instead of shipping an unverified
    suggestion.
    """
    try:
        from ml.ai_detector import AIDetector
        result = AIDetector().detect(text)
        return clip_score(result.get("overall_score", 0.0))
    except Exception as e:  # noqa: BLE001 — verification must not crash
        logger.info(f"Safe-suggest AI score degraded to unsafe: {e}")
        return 100.0


def content_words(text: str) -> set:
    if not isinstance(text, str):
        return set()
    normalized = text.lower()
    for pattern, replacement in _COMPARE_RULES:
        normalized = pattern.sub(replacement, normalized)
    return {
        w for w in re.findall(r"[a-z0-9']+", normalized)
        if len(w) >= 3
    }


def preserved_ratio(original: str, suggestion: str) -> float:
    """Fraction of the original's content words kept (set-based)."""
    original_words = content_words(original)
    if not original_words:
        return 1.0
    suggestion_words = content_words(suggestion)
    return len(original_words & suggestion_words) / len(original_words)


def verify_suggestion(suggestion: str, original: str,
                      threshold: float) -> dict:
    """Two-leg verification: AI score + preservation. Total, never raises."""
    if not isinstance(suggestion, str) or not suggestion.strip():
        return {
            "ai_score": 100.0,
            "preserved_ratio": 0.0,
            "safe": False,
            "reasons": ["The suggestion is empty."],
        }

    # A crashing scorer means verification cannot vouch for the
    # suggestion: treat it as UNSAFE, never as "safe".
    try:
        score = ai_score(suggestion)
    except Exception as e:  # noqa: BLE001 — total verification
        logger.info(f"Safe-suggest score failed, treating unsafe: {e}")
        score = 100.0
    score = clip_score(score)
    ratio = round(preserved_ratio(original, suggestion), 4)
    reasons = []
    if score > threshold:
        reasons.append(
            f"The suggestion scores {score:.1f}/100 on AI detection, "
            f"above your risk threshold of {threshold:.0f}."
        )
    if ratio < MIN_PRESERVED_RATIO:
        reasons.append(
            f"The suggestion keeps only {ratio:.0%} of your original "
            f"wording (minimum {MIN_PRESERVED_RATIO:.0%}) — that would "
            "replace your voice rather than improve it."
        )
    return {
        "ai_score": round(score, 1),
        "preserved_ratio": ratio,
        "safe": not reasons,
        "reasons": reasons,
    }


# ---------------------------------------------------------------------------
# Suggestion sources: LLM + deterministic template
# ---------------------------------------------------------------------------

def clean_suggestion(raw, original: str) -> str:
    """Strip fences/labels/wrapping quotes; bound the length."""
    if not isinstance(raw, str):
        return ""
    text = _FENCE_RE.sub("", raw).strip()
    text = _LABEL_RE.sub("", text).strip()
    if len(text) >= 2 and text[0] in "\"'\u201c" and text[-1] in "\"'\u201d":
        text = text[1:-1].strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    limit = max(500, len(original) * 3)
    if len(text) > limit:
        text = text[:limit]
    return text.strip()


def template_suggest(text: str) -> str:
    """Deterministic offline improvement: spacing, punctuation,
    contractions, sentence capitalisation, stock-phrase tightening.

    Total on hostile input; never raises; meaning-safe rules only.
    """
    if not isinstance(text, str) or not text.strip():
        return ""
    result = text
    for pattern, replacement in _TEMPLATE_RULES:
        result = pattern.sub(replacement, result)
    result = _SENTENCE_CAP_RE.sub(
        lambda m: m.group(1) + m.group(2).upper(), result
    )
    result = result.strip()
    if result and result[0].islower():
        result = result[0].upper() + result[1:]
    if result and result[-1] not in ".!?":
        result += "."
    return result


def _call_llm(system: str, user: str, temperature: float):
    """One LLM call; returns ``(content, error)``. Never raises."""
    try:
        from services.groq_service import _call_groq
        max_tokens = min(4000, 500 + len(user))
        result = _call_groq(system, user,
                            temperature=temperature,
                            max_tokens=max_tokens)
    except Exception as e:  # noqa: BLE001 — any failure -> template path
        return "", f"LLM error: {str(e)[:200]}"
    if not isinstance(result, dict) or not result.get("success"):
        error = (result.get("error", "LLM unavailable")
                 if isinstance(result, dict) else "LLM unavailable")
        return "", str(error)[:300]
    content = result.get("content", "")
    if not isinstance(content, str) or not content.strip():
        return "", "model returned empty output"
    return content, None


def _generate(text: str, goal: str):
    user_prompt = f"Goal: {goal}\n\nText:\n{text}"
    return _call_llm(SYSTEM_PROMPT, user_prompt, temperature=0.4)


def _repair(text: str, goal: str, previous: str, verification: dict):
    reasons = " ".join(verification.get("reasons", []))
    user_prompt = (
        f"Goal: {goal}\n\nOriginal text:\n{text}\n\n"
        f"Your previous suggestion (flagged):\n{previous}\n\n"
        f"Problems: {reasons}\n\nOutput ONLY the repaired text."
    )
    return _call_llm(REPAIR_SYSTEM_PROMPT, user_prompt, temperature=0.9)


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

def _audit_entry(step: int, source: str, verification: dict) -> dict:
    return {
        "step": step,
        "engine": source,
        "ai_score": verification["ai_score"],
        "preserved_ratio": verification["preserved_ratio"],
        "accepted": verification["safe"],
        "reasons": list(verification["reasons"]),
    }


def _response(*, source: str, accepted: bool, suggestion: str,
              goal: str, threshold: float, verification: dict,
              rounds: int, audit: list, degraded: bool,
              llm_error: str | None = None) -> dict:
    return {
        "success": True,
        "engine": source,
        "accepted": accepted,
        "suggestion": suggestion if accepted else "",
        "goal": goal,
        "risk_threshold": threshold,
        "verification": verification,
        "rounds": rounds,
        "degraded": degraded,
        "audit": audit,
        **({"llm_error": llm_error} if llm_error else {}),
    }


def suggest(text: str, goal: str = "all", risk_threshold=None) -> dict:
    """Suggest improvements with a verified safety guarantee.

    ALWAYS returns ``success: True`` — degrading through LLM repair to
    the deterministic template, and finally to an explicit refusal
    (``accepted: False``) when nothing can be verified safe.
    """
    goal = resolve_goal(goal)
    threshold = resolve_threshold(risk_threshold)
    audit: list = []
    # Totality: the service never raises on hostile input — non-string
    # text degrades to empty (the view 400s these before we get here).
    if not isinstance(text, str):
        text = ""

    def template_step(llm_error: str | None, degraded: bool):
        suggestion = template_suggest(text)
        verification = verify_suggestion(suggestion, text, threshold)
        audit.append(_audit_entry(len(audit) + 1, "template", verification))
        return _response(
            source="template",
            accepted=verification["safe"],
            suggestion=suggestion,
            goal=goal,
            threshold=threshold,
            verification=verification,
            rounds=len(audit),
            audit=audit,
            degraded=degraded,
            llm_error=llm_error,
        )

    def refused(llm_error: str | None, degraded: bool):
        worst = audit[-1] if audit else {
            "ai_score": 100.0, "preserved_ratio": 0.0,
            "reasons": ["No suggestion could be verified safe."],
        }
        verification = {
            "ai_score": worst["ai_score"],
            "preserved_ratio": worst["preserved_ratio"],
            "safe": False,
            "reasons": list(worst["reasons"]),
        }
        return _response(
            source=audit[-1]["engine"] if audit else "template",
            accepted=False,
            suggestion="",
            goal=goal,
            threshold=threshold,
            verification=verification,
            rounds=len(audit),
            audit=audit,
            degraded=degraded,
            llm_error=llm_error,
        )

    # --- Engine: template mode never touches the LLM --------------------
    if engine() == "template":
        return template_step(None, degraded=False)

    # --- Round 1: LLM suggestion ----------------------------------------
    content, error = _generate(text, goal)
    if error:
        # LLM unavailable up front: deterministic fallback immediately.
        return template_step(error, degraded=True)

    suggestion = clean_suggestion(content, text)
    if not suggestion:
        return template_step("model returned empty output", degraded=True)

    verification = verify_suggestion(suggestion, text, threshold)
    audit.append(_audit_entry(1, "llm", verification))
    if verification["safe"]:
        return _response(
            source="llm", accepted=True, suggestion=suggestion,
            goal=goal, threshold=threshold, verification=verification,
            rounds=len(audit), audit=audit, degraded=False,
        )

    # --- Round 2: LLM repair of the flagged suggestion -------------------
    repaired, repair_error = _repair(text, goal, suggestion, verification)
    if not repair_error:
        repaired = clean_suggestion(repaired, text)
        if repaired:
            verification = verify_suggestion(repaired, text, threshold)
            audit.append(_audit_entry(len(audit) + 1, "llm", verification))
            if verification["safe"]:
                return _response(
                    source="llm", accepted=True, suggestion=repaired,
                    goal=goal, threshold=threshold,
                    verification=verification, rounds=len(audit),
                    audit=audit, degraded=False,
                )
        else:
            repair_error = "model returned empty output"

    # --- Round 3: deterministic template of the ORIGINAL text ------------
    template_result = template_step(
        repair_error or "suggestion could not be verified safe",
        degraded=True,
    )
    if template_result["accepted"]:
        return template_result
    return refused(
        repair_error or "suggestion could not be verified safe",
        degraded=True,
    )
