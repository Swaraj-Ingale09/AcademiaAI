"""Shared Groq LLM client used by every AI feature (paraphrase, grammar,
humanize, citations).

Model catalogue — verified against the official Groq docs (Dec 2026). The
models that used to be hardcoded here are all RETIRED and returned 400/404
on every call, which silently killed the four LLM features:
    * llama-3.3-70b-versatile — retired 2026-08-16
    * llama3-70b-8192         — retired 2025-08-30
    * qwen-qwq-32b            — retired 2025-07-14 (was in citation_service)

Design notes:
    * Models are env-overridable (GROQ_MODEL / GROQ_MODEL_FALLBACK) so a
      retirement never requires a code change again.
    * Groq free-tier quotas are PER ORGANISATION, while DRF throttles are
      per user — one heavy user could burn the entire tier for everyone.
      `_acquire_quota()` adds an org-level daily counter in Redis
      (GROQ_DAILY_REQUEST_LIMIT, default 100, 0 = disabled) and fails OPEN:
      a Redis outage must never take the AI features down.
    * A total time budget (default 100s) keeps worst-case retries under the
      frontend's 120s axios timeout.
"""

import os
import requests
import json
import re
import time
import logging
from datetime import datetime, timezone

logger = logging.getLogger("apps")

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"      # primary — reasoning-capable
DEFAULT_GROQ_MODEL_FALLBACK = "qwen/qwen3.8-27b"  # fast non-reasoning fallback

MAX_RETRIES = 3
BASE_DELAY = 2
REQUEST_TIMEOUT = 60          # seconds per HTTP call
TOTAL_BUDGET_SECONDS = 100    # whole call incl. retries (frontend timeout: 120s)
MAX_RETRY_AFTER = 30          # never sleep longer than this for a single 429

# Reasoning models wrap answers in <think> ... </think> markers.
# Built from chr() so the tag literals survive intact in source;
# the pattern also removes ORPHANED open/close markers that a
# paired-only regex would miss.
_OPEN_THINK = chr(60) + "think" + chr(62)          # <think>
_CLOSE_THINK = chr(60) + "/" + "think" + chr(62)   # </think>
THINKING_TAG_RE = re.compile(
    re.escape(_OPEN_THINK) + ".*?" + re.escape(_CLOSE_THINK)
    + "|" + re.escape(_OPEN_THINK)
    + "|" + re.escape(_CLOSE_THINK),
    flags=re.DOTALL,
)

# A 400 body blaming a sampling parameter → drop it and retry the SAME model once.
_UNSUPPORTED_PARAM_RE = re.compile(r"temperature|top_p|sampling", re.IGNORECASE)


def _get_api_key() -> str:
    """Get Groq API key from environment (read at call time, not import time)."""
    return os.environ.get("GROQ_API_KEY", "")


def _get_models() -> list:
    """Primary → fallback model chain, overridable via env at call time."""
    primary = os.environ.get("GROQ_MODEL", "").strip() or DEFAULT_GROQ_MODEL
    fallback = (
        os.environ.get("GROQ_MODEL_FALLBACK", "").strip()
        or DEFAULT_GROQ_MODEL_FALLBACK
    )
    models = [primary]
    if fallback and fallback != primary:
        models.append(fallback)
    return models


def _daily_limit() -> int:
    try:
        return int(os.environ.get("GROQ_DAILY_REQUEST_LIMIT", "100"))
    except (TypeError, ValueError):
        return 100


def _quota_key() -> str:
    # UTC day so every server in the org rolls over at the same instant.
    today = datetime.now(timezone.utc).date().isoformat()
    return f"groq:quota:{today}"


def _acquire_quota() -> tuple:
    """Org-level daily request guard. Returns ``(allowed, message)``.

    Fail-open by design: without REDIS_URL, with the limit disabled, or when
    Redis errors, the request is allowed — only a working Redis counter can
    ever deny, and denial is an explicit, user-readable error (never a 500).
    """
    limit = _daily_limit()
    if limit <= 0:
        return True, ""
    redis_url = os.environ.get("REDIS_URL", "").strip()
    if not redis_url:
        return True, ""
    try:
        import redis

        client = redis.from_url(redis_url, socket_connect_timeout=1)
        key = _quota_key()
        used = client.incr(key)
        if used == 1:
            # 48h TTL — rollover-proof even if a deploy pauses the counters.
            client.expire(key, 48 * 3600)
        if used > limit:
            return (
                False,
                f"Daily AI request limit reached ({limit}/day). "
                "Please try again after midnight UTC.",
            )
        return True, ""
    except Exception as e:  # noqa: BLE001 — any failure must fail open
        logger.warning(f"GROQ quota guard skipped (fail-open): {e}")
        return True, ""


def _budget_seconds() -> float:
    try:
        return float(os.environ.get("GROQ_TOTAL_BUDGET_SECONDS", TOTAL_BUDGET_SECONDS))
    except (TypeError, ValueError):
        return float(TOTAL_BUDGET_SECONDS)


def _parse_retry_after(raw, fallback: float) -> float:
    """Retry-After header → seconds; unparseable/negative → backoff fallback.

    Deliberately NOT capped here: the caller first compares the raw wait
    against the remaining budget (a limit longer than our budget means
    "switch model now" instead of burning the budget waiting), then caps
    the actual sleep at MAX_RETRY_AFTER.
    """
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return fallback
    return value if value >= 0 else fallback


def _sleep(seconds: float, deadline: float) -> None:
    """Sleep, but never past the overall deadline."""
    remaining = deadline - time.monotonic()
    if seconds > 0 and remaining > 0:
        time.sleep(min(seconds, remaining))


def _extract_content(data) -> str:
    """Pull the answer out of a chat-completions payload.

    Handles the shapes Groq actually returns: a plain string ``content``, a
    list of content parts (OpenAI-style), or a reasoning model that spent its
    whole token budget thinking (null/empty content) — the last one raises so
    the caller falls back instead of returning an empty answer.
    """
    if not isinstance(data, dict):
        raise ValueError("response root is not an object")
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ValueError("response has no choices")
    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    if not isinstance(message, dict):
        raise ValueError("choice has no message")

    content = message.get("content")
    if isinstance(content, list):
        content = "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    if not isinstance(content, str) or not content.strip():
        raise ValueError("empty content (model spent its budget on reasoning)")

    cleaned = THINKING_TAG_RE.sub("", content).strip()
    if not cleaned:
        raise ValueError("content contained only reasoning markers")
    return cleaned


def _call_groq(system_prompt: str, user_prompt: str, temperature: float = 0.7, max_tokens: int = 4096) -> dict:
    """Make a call to the Groq API with retry logic and model fallback.

    Returns ``{"success": True, "content", "duration_ms", "model"}`` or
    ``{"success": False, "error", "content": ""}`` (+ ``quota_exceeded`` when
    the org-level daily guard denied the request).
    """
    api_key = _get_api_key()
    if not api_key:
        return {"success": False, "error": "GROQ_API_KEY not configured", "content": ""}

    allowed, quota_msg = _acquire_quota()
    if not allowed:
        return {
            "success": False,
            "error": quota_msg,
            "content": "",
            "quota_exceeded": True,
        }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    models = _get_models()
    deadline = time.monotonic() + _budget_seconds()
    last_error = None

    for model_index, model in enumerate(models):
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        dropped_sampling = False
        attempt = 0

        while attempt < MAX_RETRIES:
            if time.monotonic() >= deadline:
                last_error = "AI request exceeded its time budget"
                break
            attempt += 1

            try:
                start = time.time()
                response = requests.post(
                    GROQ_API_URL, headers=headers, json=payload, timeout=REQUEST_TIMEOUT
                )
            except requests.exceptions.Timeout:
                last_error = "Request timed out"
                if attempt >= MAX_RETRIES:
                    break
                _sleep(BASE_DELAY * (2 ** (attempt - 1)), deadline)
                continue
            except requests.exceptions.RequestException as e:
                last_error = str(e)
                if attempt >= MAX_RETRIES:
                    break
                _sleep(BASE_DELAY * (2 ** (attempt - 1)), deadline)
                continue

            code = response.status_code
            headers_dict = getattr(response, "headers", None) or {}
            body = getattr(response, "text", "") or ""

            if code == 429:
                last_error = "Groq rate limited"
                backoff = BASE_DELAY * (2 ** (attempt - 1))
                retry_after = _parse_retry_after(headers_dict.get("Retry-After"), backoff)
                remaining = deadline - time.monotonic()
                # Rate limits are per-model: if we can't wait this one out
                # inside the budget (or are out of attempts), move on.
                if attempt >= MAX_RETRIES or retry_after > remaining:
                    break
                _sleep(retry_after, deadline)
                continue

            if code in (401, 403):
                # Same key for every model — falling back would just repeat it.
                return {
                    "success": False,
                    "error": f"Groq API key rejected ({code})",
                    "content": "",
                }

            if 400 <= code < 500:
                # 400s are model-specific (unknown model, unsupported param).
                # If the body blames a sampling param, retry the SAME model
                # once without it; otherwise switch to the fallback model.
                if code == 400 and not dropped_sampling and _UNSUPPORTED_PARAM_RE.search(body):
                    # Rebind instead of mutate: the dict already handed to
                    # requests keeps its original shape (mocks/logging see
                    # what was actually sent).
                    payload = {
                        k: v for k, v in payload.items()
                        if k not in ("temperature", "top_p")
                    }
                    dropped_sampling = True
                    attempt -= 1  # this corrective retry is free
                    continue
                last_error = f"Groq error {code}: {body[:300]}"
                break

            if code >= 500:
                last_error = f"Groq server error {code}"
                if attempt >= MAX_RETRIES:
                    break
                _sleep(BASE_DELAY * (2 ** (attempt - 1)), deadline)
                continue

            # 2xx — parse the payload
            try:
                data = response.json()
            except ValueError:
                last_error = "Malformed JSON from Groq"
                break  # garbage from this model → try the next one
            try:
                content = _extract_content(data)
            except (KeyError, IndexError, TypeError, ValueError) as e:
                last_error = f"Failed to parse response: {e}"
                break

            duration_ms = int((time.time() - start) * 1000)
            if model_index > 0:
                logger.info(f"Used fallback model {model} successfully")
            return {
                "success": True,
                "content": content,
                "duration_ms": duration_ms,
                "model": model,
            }

    return {"success": False, "error": last_error or "All models exhausted", "content": ""}


PARAPHRASE_PROMPTS = {
    "standard": (
        "Paraphrase the following text completely. Change sentence structures, use synonyms, "
        "and rephrase ideas while keeping the original meaning. Make it sound natural and unique. "
        "Do not copy any phrases directly."
    ),
    "fluency": (
        "Improve the fluency of the following text. Fix awkward phrasing, make sentences flow "
        "naturally, and ensure the text reads smoothly. Make minimal changes - only fix what "
        "sounds unnatural. Preserve the original meaning and vocabulary as much as possible."
    ),
    "formal": (
        "Rewrite the following text in a formal professional tone. Remove any casual language, "
        "contractions, or informal phrases. Use professional vocabulary suitable for business "
        "communications, official documents, or corporate reports."
    ),
    "academic": (
        "Rewrite the following text in formal academic tone. Use scholarly vocabulary, complex "
        "sentence structures, and proper academic phrasing suitable for peer-reviewed journals. "
        "Maintain all facts, citations, and meaning. Use hedging language where appropriate."
    ),
    "simplify": (
        "Simplify the following text to make it easier to understand. Use shorter sentences, "
        "common words, and clear explanations. Avoid jargon and complex vocabulary. "
        "Keep the core meaning intact while making it accessible to a general audience."
    ),
    "creative": (
        "Rewrite the following text with creative flair. Use vivid language, varied sentence "
        "structures, and engaging expressions. Take creative liberties while preserving the "
        "core meaning. Make it compelling and interesting to read."
    ),
    "expand": (
        "Expand the following text by adding relevant details, examples, explanations, and "
        "supporting information. Increase the word count significantly while maintaining "
        "coherence and adding value. Keep the original meaning intact."
    ),
    "shorten": (
        "Shorten the following text while keeping all essential information. Remove redundancy, "
        "condense sentences, and eliminate unnecessary words. Be concise but preserve the "
        "complete meaning and all key points."
    ),
    "humanize": (
        "Rewrite the following text to sound completely natural and human-written. Vary "
        "sentence lengths, use conversational transitions, add slight imperfections, and "
        "break any patterns that sound robotic or AI-generated. Use natural word choices, "
        "informal connectors, and human-like rhythm. The goal is text that reads as if a "
        "real person wrote it naturally."
    ),
}


def rewrite_text(text: str, mode: str = "standard", options: dict = None) -> dict:
    """
    Rewrite text using Groq API with 10 modes.
    Options: synonym_level (0-1), freeze_words (list), custom_instruction (str)
    """
    options = options or {}
    synonym_level = options.get("synonym_level", 0.5)
    freeze_words = options.get("freeze_words", [])
    custom_instruction = options.get("custom_instruction", "")

    if mode == "custom" and custom_instruction:
        system_prompt = (
            "You are an expert text rewriter. Follow the user's custom instructions precisely. "
            "Maintain the original meaning while applying the requested style."
        )
        user_prompt = f"Custom instruction: {custom_instruction}\n\nText to rewrite:\n{text}"
    else:
        base_prompt = PARAPHRASE_PROMPTS.get(mode, PARAPHRASE_PROMPTS["standard"])

        synonym_note = ""
        if synonym_level < 0.3:
            synonym_note = " Make minimal synonym changes - preserve original wording where possible."
        elif synonym_level > 0.7:
            synonym_note = " Use many different synonyms and restructure sentences aggressively."

        freeze_note = ""
        if freeze_words:
            freeze_note = f" Do NOT change these words: {', '.join(freeze_words)}"

        system_prompt = (
            "You are an expert text rewriter and paraphrasing assistant. "
            "Your job is to rewrite text so it is completely unique while "
            "preserving the original meaning. Never copy phrases directly. "
            "Always restructure sentences and use different vocabulary."
        )
        user_prompt = f"{base_prompt}{synonym_note}{freeze_note}\n\nText:\n{text}"

    result = _call_groq(system_prompt, user_prompt, temperature=0.7)

    if result["success"]:
        original_words = text.split()
        rewritten_words = result["content"].split()
        change_pct = 0.0
        if original_words:
            changed = sum(1 for a, b in zip(original_words, rewritten_words) if a != b)
            change_pct = round((changed / max(len(original_words), 1)) * 100, 1)

        return {
            "success": True,
            "rewritten_text": result["content"],
            "original_length": len(text.split()),
            "rewritten_length": len(result["content"].split()),
            "change_percentage": change_pct,
            "mode": mode,
            "duration_ms": result["duration_ms"],
        }
    else:
        failure = {
            "success": False,
            "error": result.get("error", "Rewriting failed"),
            "rewritten_text": "",
        }
        if result.get("quota_exceeded"):
            failure["quota_exceeded"] = True
        return failure


def grammar_engine() -> str:
    """Resolved grammar engine (env ``GRAMMAR_ENGINE``, default ``hybrid``)."""
    value = str(os.environ.get("GRAMMAR_ENGINE", "hybrid")).strip().lower()
    return value if value in ("hybrid", "languagetool", "llm") else "hybrid"


def check_grammar(text: str, mode: str = "standard") -> dict:
    """Check grammar, routed by ``GRAMMAR_ENGINE`` (default ``hybrid``):

    hybrid       → LanguageTool first (free, deterministic, ~200ms),
                   LLM fallback when LT is down/rate-limited/misconfigured
    languagetool → LanguageTool only; its failure IS the response
    llm          → Groq only (the pre-audit behaviour)

    Both paths return the identical contract, so views and the frontend
    cannot tell which engine ran.
    """
    engine = grammar_engine()

    if engine in ("hybrid", "languagetool"):
        try:
            from services import languagetool
            lt = languagetool.check(text, mode=mode)
        except Exception as e:  # noqa: BLE001 — engine must never crash a view
            lt = {"success": False, "error": f"LanguageTool failed: {str(e)[:200]}"}

        if lt.get("success"):
            return {**lt, "engine": "languagetool"}

        if engine == "languagetool":
            return {
                "success": False,
                "error": lt.get("error", "LanguageTool unavailable"),
                "issues": [],
                "score": 0,
                "issue_count": 0,
                "engine": "languagetool",
            }
        logger.info(
            f"LanguageTool unavailable ({lt.get('error')}); "
            "grammar check falling back to LLM"
        )

    return _llm_check(text, mode)


def _llm_check(text: str, mode: str = "standard") -> dict:
    """LLM grammar path (the pre-audit behaviour) — hybrid's fallback."""
    mode_prompts = {
        "basic": "Check for common grammar errors, spelling mistakes, and punctuation issues.",
        "standard": "Check for grammar errors, spelling mistakes, punctuation issues, and style improvements.",
        "academic": "Check for grammar errors with focus on academic writing conventions. Flag informal language, unclear references, and weak transitions.",
        "esl": "Check for grammar errors common among non-native English speakers. Focus on article usage (a/an/the), preposition errors, verb tense consistency, and word order. Explain each fix clearly.",
        "strict": "Perform strict proofreading. Flag every grammar issue, spelling error, punctuation mistake, weak word choice, passive voice, and style inconsistency. Be thorough.",
    }

    mode_instruction = mode_prompts.get(mode, mode_prompts["standard"])

    system_prompt = (
        "You are an expert grammar and writing assistant. "
        f"{mode_instruction} "
        "Return a JSON response with: "
        '{"issues": [{"type": "grammar|spelling|punctuation|style|clarity", '
        '"original": "text with issue", "suggestion": "corrected text", '
        '"explanation": "why this is wrong", "severity": "low|medium|high", '
        '"position_start": 0, "position_end": 0}], '
        '"score": 0-100, "corrected_text": "full corrected version of the text"}'
    )

    result = _call_groq(system_prompt, f"Check the following text:\n\n{text}", temperature=0.3)

    if result["success"]:
        content = result["content"]
        try:
            start = content.index("{")
            end = content.rindex("}") + 1
            json_str = content[start:end]
            parsed = json.loads(json_str)
            if not isinstance(parsed, dict):
                raise ValueError("JSON root is not an object")
        except (ValueError, json.JSONDecodeError) as e:
            # Never fabricate a passing score when the model's response is
            # unusable — report the failure so the caller can show it.
            return {
                "success": False,
                "error": "The grammar model returned an unreadable response. Please retry.",
                "detail": str(e)[:200],
                "issues": [],
                "score": 0,
                "issue_count": 0,
                "duration_ms": result["duration_ms"],
            }

        issues = parsed.get("issues") or []
        if not isinstance(issues, list):
            issues = []

        # Validate each issue: positions must be ints inside the text bounds.
        text_len = len(text)
        validated = []
        for issue in issues:
            if not isinstance(issue, dict):
                continue
            try:
                ps = int(issue.get("position_start", 0))
                pe = int(issue.get("position_end", 0))
            except (TypeError, ValueError):
                ps, pe = 0, 0
            if ps < 0 or pe < 0 or ps > text_len or pe > text_len or pe < ps:
                ps, pe = 0, 0
            issue["position_start"] = ps
            issue["position_end"] = pe
            issue.setdefault("type", "grammar")
            issue.setdefault("severity", "medium")
            validated.append(issue)

        try:
            raw_score = float(parsed.get("score", 0))
        except (TypeError, ValueError):
            raw_score = 0.0
        score = max(0.0, min(100.0, raw_score))

        corrected = parsed.get("corrected_text")
        if not isinstance(corrected, str) or not corrected.strip():
            corrected = text

        return {
            "success": True,
            "issues": validated,
            "score": score,
            "corrected_text": corrected,
            "issue_count": len(validated),
            "duration_ms": result["duration_ms"],
        }
    else:
        failure = {
            "success": False,
            "error": result.get("error", "Grammar check failed"),
            "issues": [],
            "score": 0,
        }
        if result.get("quota_exceeded"):
            failure["quota_exceeded"] = True
        return failure


def humanize_text(text: str, mode: str = "standard") -> dict:
    """Make AI-generated text sound human-written."""
    mode_prompts = {
        "standard": (
            "Make this text sound naturally human-written. Vary sentence lengths, "
            "use natural transitions, and break any robotic patterns."
        ),
        "aggressive": (
            "Completely rewrite this text to sound maximally human. Use casual transitions, "
            "vary sentence structure dramatically, add natural imperfections, use contractions, "
            "and ensure no AI-detection patterns remain. This must pass Turnitin and GPTZero."
        ),
        "academic": (
            "Rewrite this text to sound like a human academic wrote it. Use natural scholarly "
            "language, varied sentence structures, hedging phrases, and the kind of minor "
            "imperfections that distinguish human academic writing from AI output."
        ),
    }

    prompt = mode_prompts.get(mode, mode_prompts["standard"])

    system_prompt = (
        "You are an expert at making AI-generated text sound completely human-written. "
        "Your rewriting eliminates all statistical patterns that AI detectors look for: "
        "uniform sentence length, predictable transitions, low perplexity, and repetitive syntax. "
        "The output should be indistinguishable from natural human writing."
    )

    result = _call_groq(system_prompt, f"{prompt}\n\nText:\n{text}", temperature=0.8)

    if result["success"]:
        return {
            "success": True,
            "humanized_text": result["content"],
            "original_length": len(text.split()),
            "humanized_length": len(result["content"].split()),
            "mode": mode,
            "duration_ms": result["duration_ms"],
        }
    else:
        failure = {
            "success": False,
            "error": result.get("error", "Humanization failed"),
            "humanized_text": "",
        }
        if result.get("quota_exceeded"):
            failure["quota_exceeded"] = True
        return failure
