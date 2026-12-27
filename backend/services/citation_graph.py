"""Autonomous Citation Graph Builder (plan feature #2).

Turns a piece of writing plus its sources into a directed knowledge graph:

    Claim c0 ──supports (0.87)──▶ Source s1
    Claim c2 ◀─contradicts (0.33)── Source s0

Deliverables locked by tests/test_citation_graph_extreme.py:

  * ``extract_claims`` — deterministic assertion-sentence extraction with a
    relaxation pass (marker-free prose still yields claims when the text
    has no assertion verbs at all), bounded and total on hostile input.
  * Linking — ``CITATION_GRAPH_ENGINE`` (default ``auto``): one LLM call
    proposing supports/contradicts edges with confidences, validated
    against the REAL claim/source ids (hallucinated ids, bogus relations
    and non-numeric confidences are dropped); any failure — quota,
    exception, unparseable JSON, zero usable links — degrades to a
    deterministic token-overlap heuristic so the endpoint ALWAYS returns a
    graph. ``heuristic`` skips the LLM entirely.
  * Gaps — computed from the FINAL edges regardless of engine:
    ``no_sources``, per-claim ``uncited_claim`` (capped + summary),
    ``topic_imbalance`` (a topic with many claims and ≤1 supporting
    source) and ``contradiction`` alerts.
  * References — the user's sources are formatted with the existing
    ``citation_formatter.format_bibliography`` (offline CSL engines), so
    the graph ships an automatic reference list in the requested style.
"""

import logging
import math
import re
from collections import Counter

logger = logging.getLogger("apps")

MAX_CLAIMS = 25
MAX_SOURCES = 10
MAX_LINKS_PER_CLAIM = 2
MAX_LLM_LINKS = 100
MIN_CLAIM_WORDS = 8
CLAIM_CHARS = 500
PROMPT_CLAIM_CHARS = 160
RELAX_MIN_MARKER_CLAIMS = 3   # below this, fall back to ALL sentences
HEURISTIC_MIN_OVERLAP = 0.25
HEURISTIC_CONFIDENCE_SCALE = 1.6
HEURISTIC_CONFIDENCE_CAP = 0.95
TOPIC_MIN_CLAIMS = 3          # topic imbalance needs a real cluster
TOPIC_MAX_GAPS = 5
UNCITED_MAX_GAPS = 10

VALID_ENGINES = ("auto", "heuristic")
VALID_RELATIONS = ("supports", "contradicts")
VALID_STYLES = ("apa", "mla", "chicago", "harvard", "ieee", "vancouver")

ASSERTION_RE = re.compile(
    r"\b(is|are|was|were|shows?|demonstrates?|indicates?|suggests?|proves?|"
    r"confirms?|reveals?|finds?|found|argues?|because|therefore|thus|hence|"
    r"due to|results? in|leads? to|increases?|decreases?|improves?|reduces?|"
    r"affects?|implies?|concludes?|evidence|supports?|compared|associated|"
    r"correlates?|causes?|enables?|prevents?)\b",
    re.IGNORECASE,
)

STOPWORDS = frozenset(
    "a an the and or but if then than that this these those of in on at to "
    "for from by with as it its is are was were be been being we our you your "
    "i my he she they them their his her not no so do does did can could "
    "may might will would should must about into over under after before "
    "between during while more most some any all each other such also there"
    "here when where which who whom what how why".split()
)

SYSTEM_PROMPT = (
    "You are a scholarly claim-graph analyst. You receive CLAIMS extracted "
    "from a student's writing and SOURCES (their cited material). Decide "
    "for each claim-source pair whether the source SUPPORTS or CONTRADICTS "
    "the claim, based only on the text shown. Respond with STRICT JSON only "
    "— no prose, no markdown fences:\n"
    '{"links": [{"claim_id": "c0", "source_id": "s0", '
    '"relation": "supports", "confidence": 0.87}]}\n'
    "Rules: claim_id and source_id MUST be exactly the ids you were given "
    "(never invent ids). relation MUST be supports or contradicts. "
    "confidence is a float 0.0-1.0 reflecting evidence strength. Omit pairs "
    "with no clear relationship."
)


# ---------------------------------------------------------------------------
# Claim extraction (deterministic)
# ---------------------------------------------------------------------------

def _is_claim_candidate(sentence: str) -> bool:
    if len(sentence.split()) < MIN_CLAIM_WORDS:
        return False
    if sentence.endswith("?"):
        return False              # questions are not claims
    if sentence[:1] in "#-*>•":
        return False              # headings / list items
    return True


def extract_claims(text: str, limit: int = None) -> list:
    """Assertion sentences as claims: ``[{"id": "c0", "text": ...}]``.

    Pass 1 keeps sentences containing assertion markers (shows, therefore,
    due to, ...). If fewer than RELAX_MIN_MARKER_CLAIMS survive, the text
    simply has no assertion verbs — every qualifying declarative sentence
    becomes a claim instead (an empty graph would be useless there).
    Total on hostile input; never raises.
    """
    limit = limit or MAX_CLAIMS
    if not isinstance(text, str) or not text.strip():
        return []

    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    markers, others = [], []
    for raw in sentences:
        sentence = re.sub(r"\s+", " ", raw).strip()
        if not _is_claim_candidate(sentence):
            continue
        (markers if ASSERTION_RE.search(sentence) else others).append(
            sentence[:CLAIM_CHARS]
        )

    chosen = markers if len(markers) >= RELAX_MIN_MARKER_CLAIMS else markers + others
    return [
        {"id": f"c{i}", "text": sentence}
        for i, sentence in enumerate(chosen[:limit])
    ]


# ---------------------------------------------------------------------------
# Sources + tokenisation
# ---------------------------------------------------------------------------

def _tokens(text: str) -> set:
    if not isinstance(text, str):
        return set()
    return {
        t for t in re.findall(r"[a-z0-9]{3,}", text.lower())
        if t not in STOPWORDS
    }


def normalize_sources(raw_sources) -> list:
    """Bound + sanitise caller-provided sources, assigning s0..sN ids."""
    if not isinstance(raw_sources, list):
        return []
    out = []
    for item in raw_sources[:MAX_SOURCES]:
        if not isinstance(item, dict):
            continue
        title = item.get("title")
        if not isinstance(title, str) or not title.strip():
            continue
        snippet = item.get("snippet")
        if not isinstance(snippet, str):
            snippet = ""
        url = item.get("url")
        if not isinstance(url, str):
            url = ""
        year = item.get("year")
        if not isinstance(year, (int, str)) or isinstance(year, bool):
            year = None
        authors = item.get("authors")
        if not isinstance(authors, list):
            authors = []
        out.append({
            "id": f"s{len(out)}",
            "title": re.sub(r"\s+", " ", title).strip()[:300],
            "snippet": snippet[:500],
            "url": url[:500],
            "year": year,
            "authors": [a for a in authors[:10] if isinstance(a, str)][:10],
            "journal": item.get("journal")
            if isinstance(item.get("journal"), str) else "",
        })
    return out


# ---------------------------------------------------------------------------
# Linking: heuristic baseline + LLM enhancement
# ---------------------------------------------------------------------------

def _heuristic_links(claims: list, sources: list) -> list:
    """Token-overlap edges. Deterministic; supports-only (the heuristic
    cannot detect contradiction — that is what the LLM pass is for)."""
    links = []
    for claim in claims:
        claim_tokens = _tokens(claim["text"])
        if not claim_tokens:
            continue
        scored = []
        for source in sources:
            source_tokens = _tokens(source["title"] + " " + source["snippet"])
            if not source_tokens:
                continue
            overlap = len(claim_tokens & source_tokens) / len(claim_tokens)
            if overlap >= HEURISTIC_MIN_OVERLAP:
                scored.append((overlap, source))
        scored.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
        for overlap, source in scored[:MAX_LINKS_PER_CLAIM]:
            confidence = min(
                HEURISTIC_CONFIDENCE_CAP,
                round(overlap * HEURISTIC_CONFIDENCE_SCALE, 2),
            )
            links.append({
                "claim_id": claim["id"],
                "source_id": source["id"],
                "relation": "supports",
                "confidence": confidence,
            })
    return links


def _validate_links(raw, claims: list, sources: list) -> list | None:
    """Sanitise the model's edge list against REAL ids. None => unusable."""
    if not isinstance(raw, dict):
        return None
    links = raw.get("links")
    if not isinstance(links, list):
        return None

    claim_ids = {c["id"] for c in claims}
    source_ids = {s["id"] for s in sources}
    best = {}  # (claim, source) -> edge, keep max confidence

    for link in links[:MAX_LLM_LINKS]:
        if not isinstance(link, dict):
            continue
        claim_id = link.get("claim_id")
        source_id = link.get("source_id")
        # Ids are strings — requiring str first rejects bools (an int
        # subclass) AND unhashable junk (lists/dicts) that would otherwise
        # raise TypeError on the membership test below.
        if not isinstance(claim_id, str) or claim_id not in claim_ids:
            continue
        if not isinstance(source_id, str) or source_id not in source_ids:
            continue
        relation = link.get("relation")
        if not isinstance(relation, str):
            continue
        relation = relation.lower()
        if relation not in VALID_RELATIONS:
            continue
        confidence = link.get("confidence")
        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            confidence = 0.5
        if not math.isfinite(confidence):
            confidence = 0.5
        confidence = round(min(1.0, max(0.0, confidence)), 2)

        key = (claim_id, source_id)
        if key not in best or confidence > best[key]["confidence"]:
            best[key] = {
                "claim_id": claim_id,
                "source_id": source_id,
                "relation": relation,
                "confidence": confidence,
            }
    return list(best.values())


def _llm_links(claims: list, sources: list):
    """One LLM call for supports/contradicts edges.

    Returns ``(links | None, error | None)`` — None links means the caller
    must use the heuristic.
    """
    claim_lines = [
        f'{c["id"]}: {c["text"][:PROMPT_CLAIM_CHARS]}' for c in claims
    ]
    source_lines = [
        f'{s["id"]}: title="{s["title"][:PROMPT_CLAIM_CHARS]}" '
        f'snippet="{s["snippet"][:PROMPT_CLAIM_CHARS]}"'
        for s in sources
    ]
    user_prompt = (
        "CLAIMS:\n" + "\n".join(claim_lines) +
        "\n\nSOURCES:\n" + "\n".join(source_lines) +
        "\n\nRespond with strict JSON only."
    )

    from services.groq_service import _call_groq
    from services.defense_assistant import _extract_json  # shared parser

    result = _call_groq(SYSTEM_PROMPT, user_prompt,
                        temperature=0.2, max_tokens=2000)
    if not isinstance(result, dict) or not result.get("success"):
        error = (result.get("error", "LLM unavailable")
                 if isinstance(result, dict) else "LLM unavailable")
        return None, error

    raw = _extract_json(result.get("content", ""))
    if raw is None:
        return None, "model returned unparseable output"

    validated = _validate_links(raw, claims, sources)
    if validated is None:
        return None, "model output failed validation"
    if not validated:
        # Structurally fine but empty: the model found nothing, while the
        # overlap heuristic still can — prefer the graph with edges.
        return None, "model returned no usable links"
    return validated, None


def engine() -> str:
    """Resolved engine (env ``CITATION_GRAPH_ENGINE``, default ``auto``)."""
    import os
    value = str(os.environ.get("CITATION_GRAPH_ENGINE", "auto")).strip().lower()
    return value if value in VALID_ENGINES else "auto"


# ---------------------------------------------------------------------------
# Gaps + stats (engine-independent, computed from FINAL edges)
# ---------------------------------------------------------------------------

def _cluster_by_topic(claims: list) -> dict:
    """Group claims by their most corpus-frequent shared content token."""
    doc_freq = Counter()
    for claim in claims:
        for token in set(_tokens(claim["text"])):
            doc_freq[token] += 1

    clusters = {}
    for claim in claims:
        shared = [t for t in _tokens(claim["text"]) if doc_freq[t] > 1]
        if not shared:
            continue
        # Most frequent corpus-wide token; tie-break lexicographically for
        # determinism.
        topic = max(shared, key=lambda t: (doc_freq[t], t))
        clusters.setdefault(topic, []).append(claim["id"])
    return clusters


def build_gaps(claims: list, sources: list, links: list) -> list:
    """Alerts derived from the FINAL graph — identical for every engine."""
    gaps = []

    if not sources:
        gaps.append({
            "type": "no_sources",
            "message": (
                "No sources were provided — every claim in this text is "
                "currently uncited."
            ),
        })

    claim_by_id = {c["id"]: c for c in claims}
    source_by_id = {s["id"]: s for s in sources}
    supported = {
        l["claim_id"] for l in links
        if l["relation"] == "supports" and l["claim_id"] in claim_by_id
    }

    uncited = [c for c in claims if c["id"] not in supported]
    for claim in uncited[:UNCITED_MAX_GAPS]:
        excerpt = claim["text"][:120]
        gaps.append({
            "type": "uncited_claim",
            "claim_id": claim["id"],
            "message": f'Uncited claim: "{excerpt}" has no supporting source.',
        })
    if len(uncited) > UNCITED_MAX_GAPS:
        gaps.append({
            "type": "uncited_claim",
            "message": (
                f"{len(uncited) - UNCITED_MAX_GAPS} additional claims also "
                "lack supporting sources."
            ),
        })

    for link in links:
        if link["relation"] != "contradicts":
            continue
        source = source_by_id.get(link["source_id"])
        if source is None:
            continue
        gaps.append({
            "type": "contradiction",
            "claim_id": link["claim_id"],
            "source_id": link["source_id"],
            "message": (
                f'Source "{source["title"][:80]}" appears to contradict a '
                "claim — address it explicitly or revise the claim."
            ),
        })

    # Topic imbalance: many claims about one topic, almost no support.
    claim_sources = {}
    for link in links:
        if link["relation"] == "supports":
            claim_sources.setdefault(link["claim_id"], set()).add(
                link["source_id"]
            )
    topic_gaps = 0
    for topic, claim_ids in sorted(_cluster_by_topic(claims).items()):
        if len(claim_ids) < TOPIC_MIN_CLAIMS:
            continue
        covering = set()
        for cid in claim_ids:
            covering |= claim_sources.get(cid, set())
        if len(covering) <= 1:
            if topic_gaps >= TOPIC_MAX_GAPS:
                break
            topic_gaps += 1
            gaps.append({
                "type": "topic_imbalance",
                "topic": topic,
                "count": len(claim_ids),
                "message": (
                    f'You make {len(claim_ids)} claims about "{topic}" but '
                    f"only {len(covering)} supporting source covers them."
                ),
            })
    return gaps


def compute_stats(claims: list, sources: list, links: list) -> dict:
    claim_ids = {c["id"] for c in claims}
    supported = {
        l["claim_id"] for l in links
        if l["relation"] == "supports"
    } & claim_ids
    contradicted = {
        l["claim_id"] for l in links
        if l["relation"] == "contradicts"
    } & claim_ids
    coverage = (
        round(100.0 * len(supported) / len(claim_ids), 1)
        if claim_ids else 100.0
    )
    return {
        "claim_count": len(claim_ids),
        "source_count": len(sources),
        "cited_claims": len(supported),
        "uncited_claims": len(claim_ids - supported),
        "contradicted_claims": len(contradicted),
        "support_edges": sum(1 for l in links if l["relation"] == "supports"),
        "contradiction_edges": sum(
            1 for l in links if l["relation"] == "contradicts"
        ),
        "coverage_pct": coverage,
    }


# ---------------------------------------------------------------------------
# Reference list (reuses the offline citation engines from Phase A)
# ---------------------------------------------------------------------------

def format_references(sources: list, style: str = "apa") -> str:
    if not sources:
        return ""
    from services.citation_formatter import format_bibliography
    if style not in VALID_STYLES:
        style = "apa"
    bib = format_bibliography(sources, style)
    citations = bib.get("citations") if isinstance(bib, dict) else None
    if not isinstance(citations, list) or not citations:
        return ""
    return "\n".join(str(c) for c in citations)


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

def build_graph(text: str, raw_sources=None, style: str = "apa") -> dict:
    """Build the citation graph. ALWAYS succeeds (heuristic fallback)."""
    claims = extract_claims(text)
    sources = normalize_sources(raw_sources)

    links = None
    llm_error = None
    active_engine = "heuristic"

    if engine() == "auto" and claims and sources:
        try:
            links, llm_error = _llm_links(claims, sources)
        except Exception as e:  # noqa: BLE001 — any LLM failure -> heuristic
            links, llm_error = None, f"LLM error: {str(e)[:200]}"

    if links is None:
        links = _heuristic_links(claims, sources)
        if llm_error:
            logger.info(
                f"Citation graph fell back to heuristic: {llm_error}"
            )
    else:
        active_engine = "llm"

    return {
        "success": True,
        "engine": active_engine,
        **({"llm_error": llm_error} if llm_error else {}),
        "nodes": {"claims": claims, "sources": sources},
        "edges": links,
        "gaps": build_gaps(claims, sources, links),
        "stats": compute_stats(claims, sources, links),
        "references_markdown": format_references(
            [dict(s, year=s.get("year") or "") for s in sources], style
        ),
    }
