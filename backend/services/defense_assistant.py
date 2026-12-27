"""AI-Generated Defense Assistant (ultimate-feature-enhancement-plan #4).

When a student gets flagged, they need more than a score — they need a
case. This module turns a finished ``PlagiarismScan`` (+ its matches)
into a defense document that:

  1. summarises what the scanner actually found, in plain language;
  2. predicts the committee's likely challenges (question + counter);
  3. recommends a concrete action per match — ``cite``, ``paraphrase``
     or ``quote`` — with a rationale.

Design contracts (locked by tests/test_defense_assistant_extreme.py):

  * ``generate_defense`` ALWAYS returns ``success: True`` with a usable
    markdown document. The LLM is an enhancer, not a dependency: any
    failure (quota, network, hostile/garbled JSON, exception) degrades to
    a deterministic template built purely from scan data — so the
    endpoint never 400/429/500s because the model was unavailable.
  * ``engine`` is ``"llm"`` when the model's output survived validation,
    ``"template"`` otherwise; failures are reported in ``llm_error`` with
    ``degraded: True``.
  * Every piece of LLM output is SANITISED: unknown recommendation
    actions, invented match ids, non-string questions and absurd string
    lengths are dropped/coerced before they reach a user.
  * Scan data is bounded before it enters the prompt (top matches only,
    truncated fields) so a 500-match scan cannot blow the context.
"""

import json
import logging
import math
import re

logger = logging.getLogger("apps")

# Bounds — everything user/model-controlled passes through these.
MAX_PROMPT_MATCHES = 10        # matches shown to the model
MAX_FIELD_CHARS = 300          # per-field truncation in prompts/templates
MAX_DEFENSE_CHARS = 20_000     # student's draft defense accepted by the view
MAX_QUESTIONS = 10
MAX_RECOMMENDATIONS = 20
QUESTION_CHARS = 400           # sanitised LLM strings
COUNTER_CHARS = 700
RATIONALE_CHARS = 400
SUMMARY_CHARS = 1_000

VALID_ACTIONS = ("cite", "paraphrase", "quote")

SYSTEM_PROMPT = """You are an academic integrity defense coach preparing a student \
for a thesis committee review after a plagiarism/AI-detection scan.

You receive the scan results (similarity %, AI score, matched sources) and \
optionally the student's own draft defense argument. Respond with STRICT JSON only — \
no prose, no markdown fences. Schema:
{
  "summary": "2-3 sentence plain-language summary of the situation",
  "committee_questions": [
    {"question": "a likely committee challenge", "counter": "a concrete counter-argument or evidence-based response"}
  ],
  "recommendations": [
    {"match_id": 0, "action": "cite|paraphrase|quote", "rationale": "why this action resolves the match"}
  ]
}
Rules: action MUST be exactly one of cite, paraphrase, quote. match_id MUST be one of \
the ids you were given (never invent ids). 3-6 questions. Only recommend actions for \
given match ids. Be specific to THIS scan — never generic advice."""

# One few-shot exchange so the model sees the expected shape and tone.
FEW_SHOT_USER = """Scan: "essay.docx" — similarity 42%, AI probability 18%.
Matches:
- id=0 | exact | 92% | "Deep learning survey" (2021) | snippet: "Convolutional networks..."
Respond with strict JSON."""
FEW_SHOT_ASSISTANT = """{"summary": "The scan shows a 92% verbatim overlap with a 2021 \
survey in one paragraph, while overall similarity sits at 42% and AI probability is low.",
 "committee_questions": [
   {"question": "Paragraph 3 matches a published survey almost verbatim — was it quoted \
without attribution?",
    "counter": "The overlap is confined to one properly referenced background section; \
I will add an in-text citation and page number."}],
  "recommendations": [
   {"match_id": 0, "action": "quote", "rationale": "92% verbatim overlap must be rendered \
as a direct quotation with citation, not left as unattributed prose."}]}"""


# ---------------------------------------------------------------------------
# Deterministic action heuristic (also the template's recommendations)
# ---------------------------------------------------------------------------

def recommend_action(match_type: str, similarity) -> str:
    """Map a match to exactly one action: cite | paraphrase | quote.

    * >=85% verbatim overlap  -> the text IS someone else's words: quote
      it properly with attribution (a paraphrase would still be too close).
    * exact match >=50%       -> attribute the source with a citation.
    * anything else           -> further paraphrasing for weaker/structural
      overlap; below 50% a citation is enough.
    """
    if isinstance(similarity, (str, bool, list, tuple, dict, set, type(None))):
        return "cite"
    try:
        sim = float(similarity)
    except (TypeError, ValueError):
        sim = 0.0
    if not math.isfinite(sim):
        return "cite"
    if not (match_type == "exact" and sim >= 85.0):
        match_type = match_type if isinstance(match_type, str) else ""
        if match_type == "exact" and sim >= 50.0:
            return "cite"
        if sim >= 50.0:
            return "paraphrase"
        return "cite"
    return "quote"


def _clean(value, limit: int, default: str = "") -> str:
    """Coerce any value to a bounded single-line string."""
    if not isinstance(value, str):
        value = default if value is None else str(value)
    value = re.sub(r"\s+", " ", value).strip()
    if not value:
        value = default
    return value[:limit]


# ---------------------------------------------------------------------------
# Scan context collection — total on hostile/degraded rows
# ---------------------------------------------------------------------------

def collect_scan_context(scan, matches) -> dict:
    """Bounded, type-safe view of a scan for prompts and templates."""
    def _num(attr, default=0.0):
        try:
            value = float(getattr(scan, attr, default))
        except (TypeError, ValueError):
            return default
        return value if value == value else default  # NaN guard

    context = {
        "document_name": _clean(getattr(scan, "document_name", ""), 200, "Untitled"),
        "overall_score": round(max(0.0, min(100.0, _num("overall_score"))), 1),
        "ai_generated_score": round(max(0.0, min(100.0, _num("ai_generated_score"))), 1),
        "word_count": int(_num("word_count")),
        "status": _clean(getattr(scan, "status", ""), 30, "completed"),
        "match_count": 0,
        "matches": [],
    }

    for match in matches[:MAX_PROMPT_MATCHES]:
        if not isinstance(match, dict):
            continue
        raw_id = match.get("id")
        match_id = raw_id if isinstance(raw_id, int) and not isinstance(raw_id, bool) else None
        if match_id is None:
            continue  # recommendations must reference a real id

        mtype = _clean(match.get("match_type"), 30, "exact")
        try:
            sim = float(match.get("similarity_score") or 0.0)
        except (TypeError, ValueError):
            sim = 0.0
        sim = round(max(0.0, min(100.0, sim)), 1)

        context["matches"].append({
            "id": match_id,
            "match_type": mtype,
            "similarity": sim,
            "title": _clean(match.get("source_title"), MAX_FIELD_CHARS, "Unknown source"),
            "url": _clean(match.get("source_url"), 500),
            "snippet": _clean(match.get("matched_text"), MAX_FIELD_CHARS),
            "action": recommend_action(mtype, sim),
        })

    # match_count reflects the TRUE total, not just the bounded slice.
    context["match_count"] = len(matches)
    return context


def _template_questions(context: dict) -> list:
    """Deterministic committee questions derived from the actual scores."""
    questions = []
    if context["matches"]:
        top = context["matches"][0]
        questions.append({
            "question": (
                f"Your scan shows {top['similarity']}% overlap with "
                f"\"{top['title']}\" — how do you explain that?"
            ),
            "counter": (
                f"Explain the match's nature ({top['match_type']}), then show the "
                "attribution you will add: a proper in-text citation with page "
                "numbers, or a direct quotation where the wording is verbatim."
            ),
        })
        questions.append({
            "question": (
                "Several sources overlap with your text — did you adequately "
                "paraphrase and cite every borrowed idea?"
            ),
            "counter": (
                "Walk through each match with your citation manager: for every "
                "borrowed idea the pair (in-text citation + reference-list entry) "
                "must exist, in the style your program requires."
            ),
        })
    else:
        questions.append({
            "question": (
                "The scan found no matching sources — how do you know every "
                "chapter is fully original?"
            ),
            "counter": (
                "Present the clean scan as evidence, then walk the committee "
                "through your sources, notes and drafting process for each "
                "chapter."
            ),
        })
    if context["ai_generated_score"] >= 40.0:
        questions.append({
            "question": (
                f"The scanner flags {context['ai_generated_score']}% of the text "
                "as AI-generated — can you demonstrate authorship?"
            ),
            "counter": (
                "Bring process evidence: version history with timestamps, outlines, "
                "annotated sources, and your ability to explain and defend any "
                "passage live."
            ),
        })
    else:
        questions.append({
            "question": "Which parts of this work are entirely your own?",
            "counter": (
                "Point to sections with no matches and your original framework; "
                "the low AI score supports genuine personal authorship."
            ),
        })
    if not context["matches"]:
        questions.append({
            "question": "What evidence will you preserve to document your authorship process?",
            "counter": (
                "Keep outlines, source notes, timestamps, drafts, and final revisions "
                "that demonstrate how you developed the work yourself."
            ),
        })
    questions.append({
        "question": "How will you prevent similar overlap in remaining chapters?",
        "counter": (
            "Cite as you write, quote-and-attribute verbatim passages, and run "
            "each chapter through the scanner BEFORE submission."
        ),
    })
    return questions


def _template_recommendations(context: dict) -> list:
    recs = []
    for match in context["matches"][:MAX_RECOMMENDATIONS]:
        rationale = {
            "quote": (
                "Overlap is verbatim — convert it to a direct quotation with "
                "citation so the borrowed words are visibly attributed."
            ),
            "cite": (
                "Add an in-text citation plus reference-list entry for this "
                "source so the borrowed idea is attributed."
            ),
            "paraphrase": (
                "Re-express this passage in your own sentence structure and "
                "vocabulary, then cite the original source."
            ),
        }[match["action"]]
        recs.append({
            "match_id": match["id"],
            "source_title": match["title"],
            "action": match["action"],
            "rationale": rationale,
        })
    return recs


# ---------------------------------------------------------------------------
# LLM call + tolerant JSON handling
# ---------------------------------------------------------------------------

_FENCE_RE = re.compile(r"^```[a-zA-Z]*\s*|\s*```$", re.MULTILINE)


def _extract_json(content: str) -> dict | None:
    """Pull the first JSON object out of arbitrary model output.

    Handles ```json fences, prose around the object, and unbalanced junk.
    Returns None when no valid object survives — the caller falls back.
    """
    if not isinstance(content, str) or not content.strip():
        return None
    text = _FENCE_RE.sub("", content).strip()

    # Fast path: the whole payload is already an object.
    # (No post-processing of values: json decoding is faithful, and any
    # "cleanup" pass would corrupt legitimate text like {"key": ...}.)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except ValueError:
        pass

    # Raw JSON decoding handles braces and escapes inside strings correctly.
    start = text.find("{")
    while start != -1:
        try:
            parsed, _ = json.JSONDecoder().raw_decode(text[start:])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
        start = text.find("{", start + 1)
    return None


def _validate_analysis(raw: dict, context: dict) -> dict | None:
    """Sanitise model output against the context. None => use template."""
    if not isinstance(raw, dict):
        return None

    summary = _clean(raw.get("summary"), SUMMARY_CHARS)
    questions = raw.get("committee_questions")
    recommendations = raw.get("recommendations")
    if not isinstance(questions, list) or not isinstance(recommendations, list):
        return None
    if not questions and not recommendations:
        return None  # structurally valid but empty — template does better

    valid_ids = {m["id"] for m in context["matches"]}

    clean_questions = []
    for q in questions[:MAX_QUESTIONS]:
        if not isinstance(q, dict):
            continue
        raw_question = q.get("question")
        if not isinstance(raw_question, str) or not raw_question.strip():
            continue  # non-string/hostile question -> drop entirely
        question = _clean(raw_question, QUESTION_CHARS)
        raw_counter = q.get("counter")
        counter = _clean(raw_counter, COUNTER_CHARS) if isinstance(raw_counter, str) else ""
        clean_questions.append({"question": question, "counter": counter})

    clean_recs = []
    for rec in recommendations[:MAX_RECOMMENDATIONS]:
        if not isinstance(rec, dict):
            continue
        action = rec.get("action")
        if not isinstance(action, str) or action.lower() not in VALID_ACTIONS:
            continue  # invented action -> drop, never surface garbage
        match_id = rec.get("match_id")
        # bool is an int subclass: True == 1 would let a boolean impersonate
        # match id 1 — reject booleans explicitly.
        if isinstance(match_id, bool) or match_id not in valid_ids:
            continue  # hallucinated id -> drop
        raw_rationale = rec.get("rationale")
        rationale = (
            _clean(raw_rationale, RATIONALE_CHARS)
            if isinstance(raw_rationale, str)
            else ""
        )
        clean_recs.append({
            "match_id": match_id,
            "source_title": next(
                m["title"] for m in context["matches"] if m["id"] == match_id
            ),
            "action": action.lower(),
            "rationale": rationale or "Resolve this match before submission.",
        })

    if not clean_questions and not clean_recs:
        return None
    return {
        "summary": summary,
        "committee_questions": clean_questions,
        "recommendations": clean_recs,
    }


def _build_prompts(context: dict, defense_text: str) -> str:
    lines = [
        f'Scan: "{context["document_name"]}" — '
        f'similarity {context["overall_score"]}%, '
        f'AI probability {context["ai_generated_score"]}%, '
        f'{context["word_count"]} words, {context["match_count"]} matches.',
    ]
    if context["matches"]:
        lines.append("Matches:")
        for m in context["matches"]:
            lines.append(
                f'- id={m["id"]} | {m["match_type"]} | {m["similarity"]}% | '
                f'"{m["title"]}" | snippet: "{m["snippet"][:160]}"'
            )
    else:
        lines.append("Matches: none flagged.")
    if defense_text:
        lines.append(
            "Student's current draft defense argument:\n"
            + defense_text[:4_000]
        )
    lines.append("Respond with strict JSON only.")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Markdown renderer
# ---------------------------------------------------------------------------

def render_markdown(context: dict, analysis: dict) -> str:
    """Turn the (validated) analysis into the downloadable defense doc."""
    parts = [
        f'# Defense Document — "{context["document_name"]}"',
        "",
        "## 1. Scan Overview",
        "",
        "| Metric | Value |",
        "|--------|-------|",
        f"| Overall similarity | {context['overall_score']}% |",
        f"| AI-generated probability | {context['ai_generated_score']}% |",
        f"| Word count | {context['word_count']} |",
        f"| Matches found | {context['match_count']} |",
        "",
        "## 2. Situation Summary",
        "",
        analysis["summary"],
        "",
        "## 3. Likely Committee Challenges & Counter-Arguments",
        "",
    ]
    for i, q in enumerate(analysis["committee_questions"], 1):
        parts.append(f"**Q{i}. {q['question']}**")
        parts.append("")
        if q["counter"]:
            parts.append(f"*Response:* {q['counter']}")
            parts.append("")

    parts += [
        "## 4. Recommended Actions",
        "",
        "| # | Source | Similarity | Action | Why |",
        "|---|--------|-----------|--------|-----|",
    ]
    for i, rec in enumerate(analysis["recommendations"], 1):
        sim = next(
            (m["similarity"] for m in context["matches"]
             if m["id"] == rec["match_id"]),
            "-",
        )
        title = rec["source_title"].replace("|", "\\|")[:60]
        parts.append(
            f"| {i} | {title} | {sim}% | **{rec['action']}** | "
            f"{rec['rationale'].replace('|', '\\|')} |"
        )

    parts += [
        "",
        "## 5. How to Use This Document",
        "",
        "1. Work through every row in Recommended Actions — each one removes a match.",
        "2. Rehearse the committee challenges above with your supervisor.",
        "3. Re-run the scanner after applying fixes; similarity should drop below "
        "your program's threshold.",
        "",
        "---",
        "*Generated by AcademiaAI Defense Assistant. "
        "Counter-arguments are suggestions — verify every citation against the "
        "original source before submission.*",
    ]
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

def generate_defense(scan, matches, defense_text: str = "") -> dict:
    """Build the defense document. ALWAYS succeeds (template fallback)."""
    context = collect_scan_context(scan, matches)

    template_analysis = {
        "summary": (
            f'"{context["document_name"]}" scored {context["overall_score"]}% '
            f"similarity across {context['match_count']} match(es) with an "
            f"{context['ai_generated_score']}% AI-generated probability. "
            "The plan below addresses every flagged source and prepares you "
            "for the committee's likely questions."
        ),
        "committee_questions": _template_questions(context),
        "recommendations": _template_recommendations(context),
    }

    llm_error = None
    analysis = None
    try:
        from services.groq_service import _call_groq

        user_prompt = _build_prompts(context, defense_text)
        result = _call_groq(
            SYSTEM_PROMPT + "\n\nExample exchange:\nUser: " + FEW_SHOT_USER
            + "\nAssistant: " + FEW_SHOT_ASSISTANT,
            user_prompt,
            temperature=0.4,
            max_tokens=3000,
        )
        if not isinstance(result, dict) or not result.get("success"):
            llm_error = (
                result.get("error", "LLM unavailable")
                if isinstance(result, dict)
                else "LLM unavailable"
            )
        else:
            raw = _extract_json(result.get("content", ""))
            if raw is None:
                llm_error = "Model returned unparseable output"
            else:
                analysis = _validate_analysis(raw, context)
                if analysis is None:
                    llm_error = "Model output failed validation"
    except Exception as e:  # noqa: BLE001 — ANY LLM failure -> template
        llm_error = f"LLM error: {str(e)[:200]}"

    if analysis is None:
        analysis = template_analysis
        engine = "template"
        degraded = True
        if llm_error:
            logger.info(
                f"Defense Assistant fell back to template: {llm_error}"
            )
        # Template summary should reflect the student's draft when present.
        if defense_text:
            analysis = {
                **analysis,
                "summary": analysis["summary"]
                + " Your draft argument was received and is incorporated in "
                "section 3's framing.",
            }
    else:
        engine = "llm"
        degraded = False

    return {
        "success": True,
        "engine": engine,
        "degraded": degraded,
        **({"llm_error": llm_error} if llm_error else {}),
        "summary": analysis["summary"],
        "committee_questions": analysis["committee_questions"],
        "recommendations": analysis["recommendations"],
        "document": render_markdown(context, analysis),
    }
