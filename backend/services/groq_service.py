import os
import requests
import json
import re
import time
import logging

logger = logging.getLogger("apps")

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "llama-3.3-70b-versatile"  # Primary model — fast, high quality
GROQ_MODEL_FALLBACK = "llama3-70b-8192"  # Fallback if primary is rate-limited

MAX_RETRIES = 3
BASE_DELAY = 2


def _get_api_key() -> str:
    """Get Groq API key from environment (read at call time, not import time)."""
    return os.environ.get("GROQ_API_KEY", "")


def _call_groq(system_prompt: str, user_prompt: str, temperature: float = 0.7, max_tokens: int = 4096) -> dict:
    """Make a call to the Groq API with retry logic and model fallback."""
    api_key = _get_api_key()
    if not api_key:
        return {"success": False, "error": "GROQ_API_KEY not configured", "content": ""}

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    last_error = None
    # Try primary model first, fall back to secondary on persistent 429
    models_to_try = [GROQ_MODEL, GROQ_MODEL_FALLBACK]

    for model in models_to_try:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        for attempt in range(MAX_RETRIES):
            try:
                start = time.time()
                response = requests.post(GROQ_API_URL, headers=headers, json=payload, timeout=90)

                if response.status_code == 429:
                    retry_after = int(response.headers.get("Retry-After", BASE_DELAY * (2 ** attempt)))
                    logger.warning(f"Groq 429 on {model}, retry {attempt + 1}/{MAX_RETRIES} in {retry_after}s")
                    if attempt == MAX_RETRIES - 1:
                        break  # Try fallback model
                    time.sleep(retry_after)
                    continue

                response.raise_for_status()
                data = response.json()
                duration_ms = int((time.time() - start) * 1000)

                content = data["choices"][0]["message"]["content"]
                content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()

                if model != GROQ_MODEL:
                    logger.info(f"Used fallback model {model} successfully")

                return {"success": True, "content": content, "duration_ms": duration_ms, "model": model}

            except requests.exceptions.Timeout:
                last_error = "Request timed out"
                if attempt < MAX_RETRIES - 1:
                    time.sleep(BASE_DELAY * (2 ** attempt))
                    continue
                break
            except requests.exceptions.RequestException as e:
                last_error = str(e)
                if attempt < MAX_RETRIES - 1:
                    time.sleep(BASE_DELAY * (2 ** attempt))
                    continue
                break
            except (KeyError, IndexError) as e:
                return {"success": False, "error": f"Failed to parse response: {e}", "content": ""}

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
        return {"success": False, "error": result.get("error", "Rewriting failed"), "rewritten_text": ""}


def check_grammar(text: str, mode: str = "standard") -> dict:
    """Check grammar with mode-specific behavior."""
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
        except (ValueError, json.JSONDecodeError):
            parsed = {"issues": [], "score": 85, "corrected_text": text}

        issues = parsed.get("issues", [])
        return {
            "success": True,
            "issues": issues,
            "score": parsed.get("score", 85),
            "corrected_text": parsed.get("corrected_text", text),
            "issue_count": len(issues),
            "duration_ms": result["duration_ms"],
        }
    else:
        return {"success": False, "error": result.get("error", "Grammar check failed"), "issues": [], "score": 0}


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
        return {"success": False, "error": result.get("error", "Humanization failed"), "humanized_text": ""}
