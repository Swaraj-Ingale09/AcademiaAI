"""LanguageTool grammar engine — free public API as the primary checker.

Why hybrid: the LLM grammar path costs Groq quota, takes seconds, and its
scores drift between calls. LanguageTool is deterministic, free, and fast
(~200ms), so ``GRAMMAR_ENGINE=hybrid`` (default) runs LanguageTool first
and only falls back to the LLM when LT is unreachable, rate-limited, or
misconfigured. ``languagetool`` = LT only; ``llm`` = old behaviour.

Endpoints (``LANGUAGETOOL_URL`` env, default = the free public API):
    https://api.languagetool.org/v2/check     — free, no key, throttled
    https://api.languagetoolplus.com/v2/check — premium, needs apiKey

The premium key (``LANGUAGETOOL_API_KEY``) is sent as the official
``apiKey`` FORM parameter and read at call time.

Large texts are chunked at ``MAX_CHUNK_CHARS`` on sentence boundaries with
an offset map, so issue positions always refer to the ORIGINAL text — the
frontend highlights with them directly.

Every function here is total: hostile upstream JSON yields a clean
``success: False`` (or a clamped issue list) and never an exception.
"""

import logging
import os
import re
import time

import requests

logger = logging.getLogger("apps")

DEFAULT_LANGUAGETOOL_URL = "https://api.languagetool.org/v2/check"
MAX_CHUNK_CHARS = 18_000   # public API request-size cap, with headroom
REQUEST_TIMEOUT = 15
MAX_429_RETRIES = 1        # one immediate retry before giving up

# LanguageTool rule category id -> our issue-type vocabulary (the same five
# strings the LLM path emits; the frontend colours grammar/spelling/style).
CATEGORY_TO_TYPE = {
    "TYPOS": "spelling",
    "MORFOLOGIK_RULE_EN_US": "spelling",
    "GRAMMAR": "grammar",
    "CASING": "grammar",
    "COMPOUNDING": "grammar",
    "ENGLISH_WORD_REPEAT": "grammar",
    "ENGLISH_WORD_REPEAT_RULE": "grammar",
    "REPEATED_WORDS": "grammar",
    "PUNCTUATION": "punctuation",
    "TYPOGRAPHY": "punctuation",
    "REDUNDANCY": "style",
    "STYLE": "style",
    "COLLOQUIALISM": "style",
    "TEXT_ANALYSIS": "style",
    "SEMANTICS": "style",
    "SUBSTITUTION": "style",
}
DEFAULT_TYPE = "style"  # unknown categories are stylistic by convention

# Category NAME hints — used when only the human-readable name ships.
# Order matters: TYPOGRAPHY must be tested before TYPO or it maps to
# spelling by accident.
_NAME_HINTS = (
    ("TYPOGRAPHY", "punctuation"),
    ("PUNCTUATION", "punctuation"),
    ("TYPO", "spelling"),
    ("SPELL", "spelling"),
    ("GRAMMAR", "grammar"),
    ("CASING", "grammar"),
    ("COMPOUND", "grammar"),
    ("REDUNDAN", "style"),
    ("COLLOQUIAL", "style"),
    ("STYLE", "style"),
)

# Deterministic severity per issue type (mirrors the frontend's badge
# hierarchy: grammar=red, spelling=accent, style=brand).
SEVERITY_BY_TYPE = {
    "grammar": "high",
    "spelling": "medium",
    "punctuation": "medium",
    "style": "low",
    "clarity": "low",
}

# Score deductions are fixed weights, so identical input => identical score.
SEVERITY_DEDUCTION = {"high": 8.0, "medium": 5.0, "low": 2.0}

# basic mode only reports objective errors; other modes report everything.
BASIC_MODE_TYPES = {"grammar", "spelling", "punctuation"}

_SENTENCE_END = re.compile(r"[.!?][\s\"')\]]")
_LAST_SPACE = re.compile(r"\s")


def _mode_types(mode: str) -> set:
    if mode == "basic":
        return BASIC_MODE_TYPES
    return {"grammar", "spelling", "punctuation", "style", "clarity"}


def chunk_text(text: str, max_chars: int = None) -> list:
    """Split ``text`` into ``(chunk, offset)`` pairs on sentence boundaries.

    Coverage is exact: the chunks concatenate back to the original text, so
    ``offset + match_offset`` is always a valid index into the original.
    Falls back to whitespace, then to a hard cut, for text with no
    boundaries at all (minified/URL-only input).
    """
    max_chars = max_chars or MAX_CHUNK_CHARS
    if max_chars <= 0:
        max_chars = MAX_CHUNK_CHARS
    if len(text) <= max_chars:
        return [(text, 0)]

    chunks = []
    start = 0
    length = len(text)
    while start < length:
        end = min(start + max_chars, length)
        if end < length:
            window = text[start:end]
            # Last sentence boundary ANYWHERE in the window (not just its
            # tail — a naive search-from-end-2 only ever finds a period in
            # the final two characters and silently degrades to word-split).
            boundary = None
            for m in _SENTENCE_END.finditer(window):
                boundary = m
            if boundary:
                end = start + boundary.end()
            else:
                space = _LAST_SPACE.search(window[::-1])
                if space:
                    end = start + (len(window) - space.start())
        if end <= start:  # pathological: no usable boundary at all
            end = start + max_chars
        chunks.append((text[start:end], start))
        start = end
    return chunks


def _issue_type(rule: dict) -> str:
    category = rule.get("category") if isinstance(rule.get("category"), dict) else {}
    cat_id = str(category.get("id") or "").upper()
    if cat_id in CATEGORY_TO_TYPE:
        return CATEGORY_TO_TYPE[cat_id]
    # Fall back to the category NAME for engines that only ship names
    # (e.g. id "NEW_ID" with name "Possible Typo" -> spelling).
    cat_name = str(category.get("name") or "").upper()
    for hint, issue_type in _NAME_HINTS:
        if hint in cat_name:
            return issue_type
    return DEFAULT_TYPE


def _map_match(match, base: int, text: str) -> dict:
    """One LT match -> our issue shape. Total on hostile input."""
    rule = match.get("rule") if isinstance(match.get("rule"), dict) else {}
    issue_type = _issue_type(rule)

    try:
        offset = int(match.get("offset", 0))
    except (TypeError, ValueError):
        offset = 0
    try:
        length = int(match.get("length", 0))
    except (TypeError, ValueError):
        length = 0

    start = base + max(0, offset)
    end = start + max(0, length)
    text_len = len(text)
    start = max(0, min(start, text_len))
    end = max(start, min(end, text_len))

    replacements = match.get("replacements")
    suggestion = ""
    if isinstance(replacements, list) and replacements:
        first = replacements[0]
        if isinstance(first, dict):
            value = first.get("value")
            suggestion = value if isinstance(value, str) else ""
        elif isinstance(first, str):
            suggestion = first

    message = match.get("message")
    if not isinstance(message, str) or not message.strip():
        description = rule.get("description")
        if isinstance(description, str) and description.strip():
            message = description
        else:
            message = "LanguageTool suggestion"

    return {
        "type": issue_type,
        "original": text[start:end],
        "suggestion": suggestion,
        "explanation": message.strip()[:500],
        "severity": SEVERITY_BY_TYPE.get(issue_type, "medium"),
        "position_start": start,
        "position_end": end,
    }


def compute_score(issues: list) -> float:
    """Deterministic 0-100 score: fixed per-severity deductions, floored at 0."""
    if not issues:
        return 100.0
    deduction = 0.0
    for issue in issues:
        deduction += SEVERITY_DEDUCTION.get(issue.get("severity"), 5.0)
    return round(max(0.0, 100.0 - deduction), 1)


def apply_replacements(text: str, issues: list) -> str:
    """Apply first-suggestion fixes back into the text.

    Applied in REVERSE position order so earlier offsets stay valid, and
    overlapping spans (hostile/duplicate matches) are skipped instead of
    corrupting the output.
    """
    applied = []
    out = text
    entries = [i for i in issues if isinstance(i, dict)]

    def _start(issue):
        value = issue.get("position_start", 0)
        return value if isinstance(value, int) and not isinstance(value, bool) else 0

    for issue in sorted(entries, key=lambda i: -_start(i)):
        start = _start(issue)
        end = issue.get("position_end", 0)
        if not isinstance(end, int) or isinstance(end, bool):
            continue
        suggestion = issue.get("suggestion", "")
        if not isinstance(suggestion, str):
            continue
        if end <= start or not suggestion:
            continue
        if any(not (end <= a or start >= b) for a, b in applied):
            continue  # overlaps an already-applied fix
        applied.append((start, end))
        out = out[:start] + suggestion + out[end:]
    return out


def _post(url: str, payload: dict, headers: dict):
    """POST with a single retry on 429; returns a response or None."""
    for attempt in range(MAX_429_RETRIES + 1):
        try:
            response = requests.post(
                url, data=payload, headers=headers, timeout=REQUEST_TIMEOUT
            )
        except requests.exceptions.RequestException as e:
            logger.warning(f"LanguageTool unreachable: {e}")
            return None
        if response.status_code == 429 and attempt < MAX_429_RETRIES:
            retry_after = response.headers.get("Retry-After", "2") if getattr(response, "headers", None) else "2"
            try:
                wait = min(max(float(retry_after), 0.0), 10.0)
            except (TypeError, ValueError):
                wait = 2.0
            time.sleep(wait)
            continue
        return response
    return None


def check(text: str, language: str = "en-US", mode: str = "standard") -> dict:
    """Run LanguageTool over ``text`` (chunked with offset mapping).

    ``mode`` filters issues BEFORE scoring, so ``score`` and
    ``corrected_text`` reflect exactly what is reported (``basic`` only
    fixes objective grammar/spelling/punctuation errors).

    Returns ``{"success": True, "issues", "score", "corrected_text",
    "issue_count", "duration_ms"}`` or ``{"success": False, "error"}``.
    Never raises.
    """
    started = time.time()
    if not text or not text.strip():
        # Nothing to check — don't burn a round trip on empty input.
        return {
            "success": True,
            "issues": [],
            "score": 100.0,
            "corrected_text": text,
            "issue_count": 0,
            "duration_ms": 0,
        }

    url = os.environ.get("LANGUAGETOOL_URL", "").strip() or DEFAULT_LANGUAGETOOL_URL
    api_key = os.environ.get("LANGUAGETOOL_API_KEY", "").strip()

    payload = {"text": text, "language": language}
    if api_key:
        payload["apiKey"] = api_key  # official premium parameter
    headers = {"User-Agent": "AcademiaAI/1.0 (grammar check)"}

    try:
        all_issues = []
        for chunk, offset in chunk_text(text):
            # Always send THIS chunk — the old `payload if offset == 0`
            # shortcut shipped the FULL text on the first request, which
            # defeats chunking entirely for big documents.
            response = _post(url, {**payload, "text": chunk}, headers)
            if response is None:
                return {
                    "success": False,
                    "error": "LanguageTool is unreachable. Please retry.",
                    "issues": [],
                    "score": 0,
                    "issue_count": 0,
                }
            if response.status_code != 200:
                return {
                    "success": False,
                    "error": f"LanguageTool HTTP {response.status_code}",
                    "issues": [],
                    "score": 0,
                    "issue_count": 0,
                }
            try:
                data = response.json()
            except ValueError:
                return {
                    "success": False,
                    "error": "LanguageTool returned a malformed response. Please retry.",
                    "issues": [],
                    "score": 0,
                    "issue_count": 0,
                }
            matches = data.get("matches") if isinstance(data, dict) else None
            if not isinstance(matches, list):
                matches = []
            for match in matches:
                if not isinstance(match, dict):
                    continue
                all_issues.append(_map_match(match, offset, text))
    except Exception as e:  # noqa: BLE001 — one bad match must never 500 a view
        logger.warning(f"LanguageTool check failed: {e}")
        return {
            "success": False,
            "error": f"LanguageTool failed: {str(e)[:200]}",
            "issues": [],
            "score": 0,
            "issue_count": 0,
        }

    allowed_types = _mode_types(mode)
    all_issues = [
        i for i in all_issues if i.get("type") in allowed_types
    ]
    all_issues.sort(key=lambda i: (i["position_start"], i["position_end"]))
    return {
        "success": True,
        "issues": all_issues,
        "score": compute_score(all_issues),
        "corrected_text": apply_replacements(text, all_issues),
        "issue_count": len(all_issues),
        "duration_ms": int((time.time() - started) * 1000),
    }
