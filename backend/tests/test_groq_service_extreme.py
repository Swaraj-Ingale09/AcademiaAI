"""Extreme-condition tests for the shared Groq LLM client.

Production bugs these pin down (all discovered in the Dec 2026 AI audit):
  * Every model hardcoded here was RETIRED (llama-3.3-70b-versatile,
    llama3-70b-8192), so paraphrase/grammar/humanize/citations 400'd on
    every call — and a 400 was retried 3× per model with no fallback flag.
  * A reasoning model returning null content (budget spent thinking)
    crashed with TypeError instead of falling back.
  * Groq's free quota is PER ORGANISATION while throttles are per user —
    one heavy user could burn the whole tier with no guard.
  * No overall time budget: retries could outlive the 120s frontend timeout.

Contracts locked here:
  1. Live model catalogue, env-overridable, never the retired models.
  2. Every transport/HTTP/parse failure falls through to the next model
     and, when both die, returns a clean ``success: False`` — never a
     traceback, never an empty "success".
  3. The org daily quota denies BEFORE hitting Groq, reports
     ``quota_exceeded`` (→ HTTP 429 in views), and fails OPEN on Redis
     problems.
  4. A total time budget bounds worst-case latency.
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import patch

import requests

from services import groq_service
from services.groq_service import (
    _call_groq,
    _get_models,
    rewrite_text,
    check_grammar,
    humanize_text,
)

PRIMARY = "openai/gpt-oss-120b"
FALLBACK = "qwen/qwen3.8-27b"
RETIRED = ("llama-3.3-70b-versatile", "llama3-70b-8192", "qwen-qwq-32b")


class FakeResponse:
    """Minimal stand-in for ``requests.Response``."""

    def __init__(self, status_code=200, payload=None, text="", headers=None,
                 malformed=False):
        self.status_code = status_code
        self._payload = payload
        self.text = text if text else ("" if payload is None else str(payload))
        self.headers = headers or {}
        self._malformed = malformed

    def json(self):
        if self._malformed:
            raise ValueError("Expecting value: line 1 column 1 (char 0)")
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")


def ok(content="A rewritten answer arrives here."):
    return FakeResponse(200, {"choices": [{"message": {"content": content}}]})


@pytest.fixture(autouse=True)
def groq_env(monkeypatch):
    """Deterministic env + instant sleeps for every test in this module."""
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key")
    for var in ("GROQ_MODEL", "GROQ_MODEL_FALLBACK", "GROQ_TOTAL_BUDGET_SECONDS"):
        monkeypatch.delenv(var, raising=False)
    sleeps = []
    monkeypatch.setattr("services.groq_service.time.sleep", sleeps.append)
    yield sleeps


def _mock_post(side_effect):
    return patch("services.groq_service.requests.post", side_effect=side_effect)


# ---------------------------------------------------------------------------
# 1. Model catalogue
# ---------------------------------------------------------------------------


class TestModelCatalogue:
    def test_defaults_are_the_live_models(self):
        assert _get_models() == [PRIMARY, FALLBACK]

    def test_no_retired_model_is_referenced(self):
        assert not any(m in RETIRED for m in _get_models())

    def test_env_overrides_primary_and_fallback(self, monkeypatch):
        monkeypatch.setenv("GROQ_MODEL", "custom/primary")
        monkeypatch.setenv("GROQ_MODEL_FALLBACK", "custom/backup")
        assert _get_models() == ["custom/primary", "custom/backup"]

    def test_blank_env_falls_back_to_defaults(self, monkeypatch):
        monkeypatch.setenv("GROQ_MODEL", "   ")
        monkeypatch.setenv("GROQ_MODEL_FALLBACK", "")
        assert _get_models() == [PRIMARY, FALLBACK]

    def test_identical_fallback_is_deduped(self, monkeypatch):
        monkeypatch.setenv("GROQ_MODEL_FALLBACK", PRIMARY)
        assert _get_models() == [PRIMARY]

    def test_blank_fallback_env_means_default_not_disabled(self, monkeypatch):
        """Blank/unset env = the default chain. There is deliberately no
        'disable fallback' value — an unconfigured backup would be worse."""
        monkeypatch.setenv("GROQ_MODEL_FALLBACK", " ")
        assert _get_models() == [PRIMARY, FALLBACK]


# ---------------------------------------------------------------------------
# 2. Success paths & content extraction (reasoning models included)
# ---------------------------------------------------------------------------


class TestSuccessPaths:
    def test_happy_path_contract(self, groq_env):
        with _mock_post([ok("hello world")]) as post:
            result = _call_groq("sys", "usr")
        assert result["success"] is True
        assert result["content"] == "hello world"
        assert result["model"] == PRIMARY
        assert result["duration_ms"] >= 0
        kwargs = post.call_args.kwargs
        assert kwargs["json"]["model"] == PRIMARY
        assert kwargs["timeout"] == groq_service.REQUEST_TIMEOUT
        assert kwargs["headers"]["Authorization"] == "Bearer gsk_test_key"

    def test_thinking_tags_are_stripped(self, groq_env):
        # Tag literals are built via chr() — they do not survive
        # the message channel intact, and the point is the STRIPPING.
        open_tag = chr(60) + "think" + chr(62)
        close_tag = chr(60) + "/" + "think" + chr(62)
        raw = "The answer is 42." + open_tag + "hidden reasoning" + close_tag
        with _mock_post([ok(raw)]):
            result = _call_groq("s", "u")
        assert result["success"]
        assert result["content"] == "The answer is 42."
        assert "hidden reasoning" not in result["content"]

    def test_orphan_thinking_marker_also_stripped(self, groq_env):
        """A dangling close marker (truncated output) must not leak."""
        close_tag = chr(60) + "/" + "think" + chr(62)
        with _mock_post([ok("Done." + close_tag)]):
            result = _call_groq("s", "u")
        assert result["success"] and result["content"] == "Done."

    def test_content_parts_list_is_joined(self, groq_env):
        resp = FakeResponse(200, {"choices": [{"message": {"content": [
            {"type": "text", "text": "part one "},
            {"type": "text", "text": "part two"},
        ]}}]})
        with _mock_post([resp]):
            result = _call_groq("s", "u")
        assert result["success"] and result["content"] == "part one part two"

    def test_null_content_falls_back_to_second_model(self, groq_env):
        """Reasoning model burned its token budget → empty content must NOT
        be returned as success; the fallback model answers instead."""
        empty = FakeResponse(200, {"choices": [{"message": {"content": None}}]})
        with _mock_post([empty, ok("fallback answered")]) as post:
            result = _call_groq("s", "u")
        assert result["success"] is True
        assert result["content"] == "fallback answered"
        assert result["model"] == FALLBACK
        assert post.call_count == 2
        assert post.call_args_list[1].kwargs["json"]["model"] == FALLBACK

    def test_whitespace_only_content_falls_back(self, groq_env):
        with _mock_post([ok("   \n  "), ok("real answer")]):
            result = _call_groq("s", "u")
        assert result["success"] and result["content"] == "real answer"

    def test_malformed_json_falls_back_then_succeeds(self, groq_env):
        with _mock_post([FakeResponse(200, malformed=True), ok("ok")]) as post:
            result = _call_groq("s", "u")
        assert result["success"] and result["model"] == FALLBACK
        assert post.call_count == 2

    def test_missing_choices_falls_back(self, groq_env):
        with _mock_post([FakeResponse(200, {"choices": []}), ok("ok")]):
            result = _call_groq("s", "u")
        assert result["success"] and result["model"] == FALLBACK

    def test_non_dict_root_is_a_failure_not_a_crash(self, groq_env):
        with _mock_post([FakeResponse(200, ["not", "a", "dict"]), ok("ok")]):
            result = _call_groq("s", "u")
        assert result["success"] and result["model"] == FALLBACK

    def test_both_models_garbage_returns_clean_failure(self, groq_env):
        with _mock_post([FakeResponse(200, malformed=True),
                         FakeResponse(200, malformed=True)]):
            result = _call_groq("s", "u")
        assert result["success"] is False
        assert "Malformed JSON" in result["error"]
        assert result["content"] == ""

    def test_missing_api_key_fails_before_any_http(self, groq_env, monkeypatch):
        monkeypatch.delenv("GROQ_API_KEY")
        with _mock_post([ok()]) as post:
            result = _call_groq("s", "u")
        assert result["success"] is False
        assert "not configured" in result["error"]
        post.assert_not_called()


# ---------------------------------------------------------------------------
# 3. HTTP error handling (400 / 401 / 429 / 5xx)
# ---------------------------------------------------------------------------


class TestHttpErrors:
    def test_400_does_not_retry_same_model(self, groq_env):
        """A 400 is permanent for that model — exactly one attempt, then the
        fallback model (the old code retried 400s three times per model)."""
        bad = FakeResponse(400, text="model not found")
        with _mock_post([bad, ok("saved by fallback")]) as post:
            result = _call_groq("s", "u")
        assert result["success"] and result["model"] == FALLBACK
        assert post.call_count == 2  # 1× primary (no retries) + 1× fallback

    def test_400_blaming_temperature_drops_it_and_retries_same_model(self, groq_env):
        complain = FakeResponse(
            400, text="Invalid parameter: 'temperature' is not supported"
        )
        with _mock_post([complain, ok("after dropping temperature")]) as post:
            result = _call_groq("s", "u")
        assert result["success"] and result["model"] == PRIMARY
        first, second = [c.kwargs["json"] for c in post.call_args_list]
        assert "temperature" in first
        assert "temperature" not in second
        assert second["model"] == first["model"]

    def test_401_stops_immediately_without_fallback(self, groq_env):
        with _mock_post([FakeResponse(401, text="invalid api key")]) as post:
            result = _call_groq("s", "u")
        assert result["success"] is False
        assert "rejected" in result["error"]
        assert post.call_count == 1  # same key → no point trying fallback

    def test_429_respects_retry_after_then_succeeds(self, groq_env):
        limited = FakeResponse(429, text="rate limited", headers={"Retry-After": "7"})
        with _mock_post([limited, ok("second attempt")]) as post:
            result = _call_groq("s", "u")
        assert result["success"] is True
        assert post.call_count == 2
        assert groq_env == [7]  # slept exactly Retry-After seconds

    def test_429_persistent_primary_falls_back_after_exactly_3(self, groq_env):
        limited = FakeResponse(429, headers={"Retry-After": "1"})
        with _mock_post([limited, limited, limited, ok("fb")]) as post:
            result = _call_groq("s", "u")
        assert result["success"] and result["model"] == FALLBACK
        assert post.call_count == 4  # 3 on primary + 1 on fallback

    def test_429_on_both_models_is_a_clean_rate_limit_failure(self, groq_env):
        limited = FakeResponse(429, headers={"Retry-After": "1"})
        with _mock_post([limited] * 6):
            result = _call_groq("s", "u")
        assert result["success"] is False
        assert "rate limited" in result["error"]

    def test_huge_retry_after_skips_to_fallback_immediately(self, groq_env):
        """Retry-After beyond our budget → don't burn the budget waiting."""
        limited = FakeResponse(429, headers={"Retry-After": "3600"})
        with _mock_post([limited, ok("fb")]) as post:
            result = _call_groq("s", "u")
        assert result["success"] and result["model"] == FALLBACK
        assert post.call_count == 2
        assert groq_env == []  # never slept

    def test_garbage_retry_after_uses_backoff(self, groq_env):
        limited = FakeResponse(429, headers={"Retry-After": "soon"})
        with _mock_post([limited, ok("ok")]):
            _call_groq("s", "u")
        assert groq_env == [2]  # BASE_DELAY * 2**0

    def test_500_retries_same_model_then_succeeds(self, groq_env):
        boom = FakeResponse(500, text="server exploded")
        with _mock_post([boom, ok("recovered")]) as post:
            result = _call_groq("s", "u")
        assert result["success"] and result["model"] == PRIMARY
        assert post.call_count == 2

    def test_timeout_retries_then_succeeds(self, groq_env):
        with _mock_post([requests.exceptions.Timeout("slow"), ok("fast")]) as post:
            result = _call_groq("s", "u")
        assert result["success"] is True
        assert post.call_count == 2
        assert groq_env == [2]  # backoff after timeout

    def test_connection_error_is_retried(self, groq_env):
        with _mock_post([requests.exceptions.ConnectionError("refused"), ok("ok")]):
            result = _call_groq("s", "u")
        assert result["success"] is True

    def test_persistent_timeouts_on_both_models_fail_cleanly(self, groq_env):
        with _mock_post([requests.exceptions.Timeout("slow")] * 6):
            result = _call_groq("s", "u")
        assert result["success"] is False
        assert "timed out" in result["error"]

    def test_persistent_5xx_on_both_models_fails_with_status(self, groq_env):
        with _mock_post([FakeResponse(503, text="overloaded")] * 6):
            result = _call_groq("s", "u")
        assert result["success"] is False
        assert "503" in result["error"]


# ---------------------------------------------------------------------------
# 4. Time budget (deadline)
# ---------------------------------------------------------------------------


class TestTimeBudget:
    def test_expired_budget_before_start_makes_no_http_call(self, groq_env):
        # Stateful fake: first monotonic() sets the deadline, every later call
        # reports a time far past it — never raises StopIteration, no matter
        # how many extra calls the environment makes.
        state = {"first": True}

        def fake_monotonic():
            if state["first"]:
                state["first"] = False
                return 0.0
            return 10_000.0

        with patch("services.groq_service.time.monotonic", side_effect=fake_monotonic):
            with _mock_post([ok()]) as post:
                result = _call_groq("s", "u")
        assert result["success"] is False
        assert "time budget" in result["error"]
        post.assert_not_called()

    def test_zero_budget_env_disables_http(self, groq_env, monkeypatch):
        monkeypatch.setenv("GROQ_TOTAL_BUDGET_SECONDS", "0")
        with _mock_post([ok()]) as post:
            result = _call_groq("s", "u")
        assert result["success"] is False
        post.assert_not_called()

    def test_invalid_budget_env_falls_back_to_default(self, groq_env, monkeypatch):
        monkeypatch.setenv("GROQ_TOTAL_BUDGET_SECONDS", "not-a-number")
        with _mock_post([ok()]):
            result = _call_groq("s", "u")
        assert result["success"] is True  # default 100s budget still applies


# ---------------------------------------------------------------------------
# 5. Org-level daily quota guard
# ---------------------------------------------------------------------------


class FakeRedis:
    def __init__(self, counts=None, raises=None):
        self.counts = list(counts or [])
        self.raises = raises
        self.incr_calls = []
        self.expire_calls = []

    def incr(self, key):
        self.incr_calls.append(key)
        if self.raises:
            raise self.raises
        return self.counts.pop(0) if self.counts else 1

    def expire(self, key, ttl):
        self.expire_calls.append((key, ttl))


class TestQuotaGuard:
    @pytest.fixture(autouse=True)
    def enable_quota(self, monkeypatch):
        monkeypatch.setenv("GROQ_DAILY_REQUEST_LIMIT", "100")
        monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")

    def test_over_limit_denies_before_any_http(self, monkeypatch, groq_env):
        fake = FakeRedis(counts=[101])
        with patch("redis.from_url", return_value=fake):
            with _mock_post([ok()]) as post:
                result = _call_groq("s", "u")
        assert result["success"] is False
        assert result.get("quota_exceeded") is True
        assert "100/day" in result["error"]
        post.assert_not_called()  # never burns a real Groq request

    def test_exactly_at_limit_is_still_allowed(self, monkeypatch, groq_env):
        fake = FakeRedis(counts=[100])
        with patch("redis.from_url", return_value=fake):
            with _mock_post([ok()]):
                result = _call_groq("s", "u")
        assert result["success"] is True

    def test_one_over_limit_boundary(self, monkeypatch, groq_env):
        fake = FakeRedis(counts=[101])
        with patch("redis.from_url", return_value=fake):
            with _mock_post([ok()]):
                result = _call_groq("s", "u")
        assert result["success"] is False and result["quota_exceeded"] is True

    def test_counter_key_is_utc_day_and_first_use_sets_ttl(self, groq_env):
        fake = FakeRedis(counts=[1])
        with patch("redis.from_url", return_value=fake):
            with _mock_post([ok()]):
                _call_groq("s", "u")
        expected_day = datetime.now(timezone.utc).date().isoformat()
        assert fake.incr_calls == [f"groq:quota:{expected_day}"]
        assert fake.expire_calls == [(f"groq:quota:{expected_day}", 48 * 3600)]

    def test_ttl_not_reset_on_subsequent_increments(self, groq_env):
        fake = FakeRedis(counts=[5])
        with patch("redis.from_url", return_value=fake):
            with _mock_post([ok()]):
                _call_groq("s", "u")
        assert fake.expire_calls == []  # only used==1 seeds the TTL

    def test_limit_zero_disables_guard_entirely(self, monkeypatch, groq_env):
        monkeypatch.setenv("GROQ_DAILY_REQUEST_LIMIT", "0")
        with patch("redis.from_url") as from_url:
            with _mock_post([ok()]):
                result = _call_groq("s", "u")
        assert result["success"] is True
        from_url.assert_not_called()

    def test_garbage_limit_env_is_treated_as_default(self, monkeypatch, groq_env):
        """Non-numeric limit → the default of 100 applies, not a crash."""
        monkeypatch.setenv("GROQ_DAILY_REQUEST_LIMIT", "many")
        fake = FakeRedis(counts=[101])  # one over the default limit
        with patch("redis.from_url", return_value=fake):
            with _mock_post([ok()]) as post:
                result = _call_groq("s", "u")
        assert result["success"] is False
        assert result.get("quota_exceeded") is True
        post.assert_not_called()

    def test_no_redis_url_fails_open(self, monkeypatch, groq_env):
        monkeypatch.delenv("REDIS_URL", raising=False)
        with patch("redis.from_url") as from_url:
            with _mock_post([ok()]):
                result = _call_groq("s", "u")
        assert result["success"] is True
        from_url.assert_not_called()

    def test_redis_outage_fails_open(self, groq_env):
        with patch("redis.from_url", side_effect=ConnectionError("redis down")):
            with _mock_post([ok()]):
                result = _call_groq("s", "u")
        assert result["success"] is True  # availability over strictness

    def test_redis_incr_error_fails_open(self, groq_env):
        fake = FakeRedis(raises=RuntimeError("read-only replica"))
        with patch("redis.from_url", return_value=fake):
            with _mock_post([ok()]):
                result = _call_groq("s", "u")
        assert result["success"] is True


# ---------------------------------------------------------------------------
# 6. Feature wrappers (rewrite / grammar / humanize)
# ---------------------------------------------------------------------------


class TestFeatureWrappers:
    def test_rewrite_text_success_contract(self, groq_env):
        with _mock_post([ok("Totally different wording now.")]):
            result = rewrite_text("The original sentence stays here.", mode="standard")
        assert result["success"] is True
        assert result["rewritten_text"] == "Totally different wording now."
        assert result["mode"] == "standard"
        assert isinstance(result["change_percentage"], float)
        assert result["original_length"] == 5  # "The original sentence stays here."

    def test_rewrite_text_failure_propagates_error(self, groq_env):
        with _mock_post([FakeResponse(401, text="bad key")]):
            result = rewrite_text("some text", mode="formal")
        assert result["success"] is False
        assert "rejected" in result["error"]
        assert result["rewritten_text"] == ""

    def test_check_grammar_clamps_hostile_scores_and_positions(self, groq_env):
        import json as _json

        payload = {
            "issues": [
                {"type": "grammar", "original": "a", "suggestion": "b",
                 "explanation": "x", "severity": "high",
                 "position_start": -50, "position_end": 99999},
                "not-a-dict",
                {"position_start": "NaN", "position_end": None},
            ],
            "score": 4711,
            "corrected_text": "fixed text",
        }
        resp = FakeResponse(200, {"choices": [{"message": {"content":
            "Here you go: " + _json.dumps(payload)}}]})
        text = "some text to check"
        with _mock_post([resp]):
            result = check_grammar(text, mode="strict")
        assert result["success"] is True
        assert result["score"] == 100.0  # clamped from 4711
        assert len(result["issues"]) == 2  # non-dict dropped
        for issue in result["issues"]:
            assert 0 <= issue["position_start"] <= len(text)
            assert 0 <= issue["position_end"] <= len(text)

    def test_check_grammar_never_fabricates_a_passing_score(self, groq_env):
        """Model returns prose instead of JSON → explicit failure, score 0."""
        resp = ok("I think your text is mostly fine, good job!")
        with _mock_post([resp]):
            result = check_grammar("text", mode="basic")
        assert result["success"] is False
        assert result["score"] == 0
        assert result["issues"] == []
        assert "unreadable response" in result["error"]

    def test_check_grammar_negative_score_clamped_to_zero(self, groq_env):
        payload = '{"issues": [], "score": -100, "corrected_text": "same"}'
        with _mock_post([ok(payload)]):
            result = check_grammar("text", mode="basic")
        assert result["success"] is True and result["score"] == 0.0

    def test_humanize_text_success_contract(self, groq_env):
        with _mock_post([ok("Honestly, I just think this reads more naturally now.")]):
            result = humanize_text("This text was generated by a machine.", mode="aggressive")
        assert result["success"] is True
        assert result["humanized_text"]
        assert result["mode"] == "aggressive"
        assert result["original_length"] == 7

    def test_humanize_text_quota_denied_returns_quota_flag(self, groq_env, monkeypatch):
        monkeypatch.setattr(
            groq_service, "_acquire_quota",
            lambda: (False, "Daily AI request limit reached (100/day)."),
        )
        with _mock_post([ok()]) as post:
            result = humanize_text("text", mode="standard")
        assert result["success"] is False
        post.assert_not_called()


# ---------------------------------------------------------------------------
# 7. View-level contract: quota denial surfaces as HTTP 429
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestQuotaHttpContract:
    def test_paraphrase_returns_429_when_quota_denied(self, auth_client, monkeypatch):
        monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key")
        monkeypatch.setattr(
            groq_service, "_acquire_quota",
            lambda: (False, "Daily AI request limit reached (100/day)."),
        )
        resp = auth_client.post(
            "/api/plagiarism/paraphrase/",
            {"text": "A sentence long enough to pass the serializer checks.",
             "mode": "standard"},
            format="json",
        )
        assert resp.status_code == 429
        assert "limit reached" in str(resp.data).lower()

    def test_paraphrase_returns_500_not_429_for_ordinary_failures(
        self, auth_client, monkeypatch
    ):
        monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key")
        monkeypatch.setattr(
            groq_service, "_acquire_quota", lambda: (True, "")
        )
        with _mock_post([FakeResponse(401, text="bad key")]):
            resp = auth_client.post(
                "/api/plagiarism/paraphrase/",
                {"text": "A sentence long enough to pass the serializer checks.",
                 "mode": "standard"},
                format="json",
            )
        assert resp.status_code == 500
