"""Extreme-condition tests for the Ethical AI-Augmented Writing
Assistant — Safe Suggest (ultimate-feature-enhancement-plan #7).

Contracts locked here:
  1. Verification is two-leg and total: the suggestion's offline
     AI-detection score must be <= the user's risk threshold AND it must
     retain >= 60% of the original content wording (contraction-aware,
     so don't -> do not counts as preserved). An empty suggestion or an
     unparseable score is UNSAFE, never safe.
  2. ``resolve_threshold`` accepts user input permissively (numbers,
     numeric strings) and clamps to 0-100; junk/bool/NaN/env-invalid
     fall back to the default 50 (env ``SAFE_SUGGEST_RISK_THRESHOLD``).
  3. The deterministic template engine fixes spacing, punctuation,
     contractions, sentence capitalisation and stock phrases; it is
     idempotent, meaning-safe and total on hostile input.
  4. ``suggest()`` ALWAYS returns success=True:
       round 1 LLM suggestion -> round 2 LLM repair (if flagged)
       -> round 3 deterministic template -> explicit REFUSAL
       (accepted=False, suggestion="") when nothing verifies safe.
     Every LLM failure (quota, exception, empty output, unparseable)
     degrades to the template. ``SAFE_SUGGEST_ENGINE=template`` never
     touches the LLM (and is not "degraded" — it is the chosen mode).
  5. The audit trail records every verification step (step, engine,
     scores, verdict, reasons) with no timestamps (deterministic).
  6. Endpoint: authenticated + email-verified; JSON-object body;
     >= 10 words; <= 20,000 chars (exact boundaries); bad goal/threshold
     fall back to defaults; quota NEVER yields 429 (offline template
     keeps it answering 200); no network traffic ever.
"""

import json
import math

import pytest
from unittest.mock import patch

from services import safe_suggest
from services.safe_suggest import (
    MIN_PRESERVED_RATIO,
    clean_suggestion,
    content_words,
    engine,
    preserved_ratio,
    resolve_goal,
    resolve_threshold,
    suggest,
    template_suggest,
    verify_suggestion,
)

URL = "/api/plagiarism/suggest/"

BASE_TEXT = (
    "Yesterday I finished the lab report and I don't think the results "
    "section was very clear. We ran the experiment three times because "
    "the first two attempts were a lot of work and the data looked odd. "
    "My partner and I argue that the outlier came from the broken sensor, "
    "but I'm not entirely sure. We should repeat the trials next week."
)

GOOD_SUGGESTION = BASE_TEXT  # a "revised" version that keeps every word
JUNK_SUGGESTION = (
    "Quantum chromodynamics governs quark confinement across regimes "
    "while renormalization group flows dictate effective coupling "
    "constants at every energy scale in particle physics research."
)


def llm_ok(content):
    return {"success": True, "content": content,
            "duration_ms": 5, "model": "test-model"}


def llm_quota():
    return {"success": False,
            "error": "Daily AI request limit reached (100/day).",
            "quota_exceeded": True}


@pytest.fixture
def llm():
    with patch("services.groq_service._call_groq") as mock:
        yield mock


@pytest.fixture
def ai(monkeypatch):
    """Constant offline AI score seam for verification tests."""
    scores = {"value": 12.0}

    def _set(value):
        scores["value"] = value
        return value

    monkeypatch.setattr(safe_suggest, "ai_score", lambda t: scores["value"])
    scores["set"] = _set
    return scores


# ---------------------------------------------------------------------------
# 1. Resolvers
# ---------------------------------------------------------------------------

class TestResolvers:
    @pytest.mark.parametrize("goal,expected", [
        ("grammar", "grammar"), ("CLARITY", "clarity"),
        (" academic_tone ", "academic_tone"), ("flow", "flow"),
        ("conciseness", "conciseness"), ("all", "all"),
    ])
    def test_valid_goals(self, goal, expected):
        assert resolve_goal(goal) == expected

    @pytest.mark.parametrize("goal", [
        None, 42, True, "hack", "grammar; drop tables", "", ["grammar"],
    ])
    def test_invalid_goals_fall_back_to_all(self, goal):
        assert resolve_goal(goal) == "all"

    @pytest.mark.parametrize("value,expected", [
        (None, 50.0), (75, 75.0), ("75", 75.0), (3.7, 3.7),
        (-10, 0.0), (500, 100.0), (0, 0.0), (100, 100.0),
    ])
    def test_threshold_numeric_inputs(self, value, expected):
        assert resolve_threshold(value) == expected

    @pytest.mark.parametrize("value", [
        True, False, "abc", [], {}, float("nan"), float("inf"),
        float("-inf"), object(),
    ])
    def test_threshold_junk_falls_back_to_default(self, value):
        assert resolve_threshold(value) == 50.0

    def test_threshold_env_override(self, monkeypatch):
        monkeypatch.setenv("SAFE_SUGGEST_RISK_THRESHOLD", "80")
        assert resolve_threshold(None) == 80.0

    @pytest.mark.parametrize("raw", ["junk", "500", "-3", "nan"])
    def test_threshold_env_invalid_ignored(self, monkeypatch, raw):
        monkeypatch.setenv("SAFE_SUGGEST_RISK_THRESHOLD", raw)
        assert resolve_threshold(None) == 50.0

    @pytest.mark.parametrize("value,expected", [
        ("auto", "auto"), ("llm", "llm"), ("template", "template"),
        ("TEMPLATE", "template"), ("  llm  ", "llm"),
        ("hack", "auto"), ("", "auto"), (None, "auto"),
    ])
    def test_engine_resolution(self, value, expected, monkeypatch):
        if value is None:
            monkeypatch.delenv("SAFE_SUGGEST_ENGINE", raising=False)
        else:
            monkeypatch.setenv("SAFE_SUGGEST_ENGINE", value)
        assert engine() == expected


# ---------------------------------------------------------------------------
# 2. clean_suggestion
# ---------------------------------------------------------------------------

class TestCleanSuggestion:
    def test_strips_markdown_fence(self):
        raw = "```text\nThe revised sentence here.\n```"
        assert clean_suggestion(raw, BASE_TEXT) == "The revised sentence here."

    def test_strips_leading_label(self):
        raw = "Improved: The revised sentence here."
        assert clean_suggestion(raw, BASE_TEXT) == "The revised sentence here."

    def test_strips_wrapping_quotes(self):
        assert clean_suggestion('"The revised sentence."', BASE_TEXT) == \
            "The revised sentence."

    @pytest.mark.parametrize("raw", [None, 42, "", "   ", [], {}])
    def test_hostile_raw_returns_empty(self, raw):
        assert clean_suggestion(raw, BASE_TEXT) == ""

    def test_caps_length_to_three_times_original(self):
        raw = "x" * 10_000
        out = clean_suggestion(raw, "short text of a few words only")
        assert len(out) <= max(500, len("short text of a few words only") * 3)

    def test_collapses_excessive_newlines(self):
        raw = "Para one.\n\n\n\n\nPara two."
        assert "\n\n\n" not in clean_suggestion(raw, BASE_TEXT)


# ---------------------------------------------------------------------------
# 3. Preservation + verification
# ---------------------------------------------------------------------------

class TestPreservation:
    def test_identical_texts_fully_preserved(self):
        assert preserved_ratio(BASE_TEXT, BASE_TEXT) == 1.0

    def test_disjoint_texts_zero(self):
        assert preserved_ratio(BASE_TEXT, JUNK_SUGGESTION) == 0.0

    def test_empty_original_vacuously_preserved(self):
        assert preserved_ratio("", "anything at all goes here") == 1.0

    @pytest.mark.parametrize("original,suggestion", [
        (42, "text"), (None, "text"), (["a"], "text"),
    ])
    def test_hostile_original_never_raises(self, original, suggestion):
        assert math.isfinite(preserved_ratio(original, suggestion))

    def test_contraction_expansion_counts_as_preserved(self):
        assert preserved_ratio(
            "I don't like this approach at all",
            "I do not like this approach at all",
        ) == 1.0

    def test_content_words_normalize_case_and_contractions(self):
        assert content_words("DON'T Panic") == content_words("do not panic")

    def test_template_output_stays_above_preservation_floor(self):
        ratio = preserved_ratio(BASE_TEXT, template_suggest(BASE_TEXT))
        assert ratio >= MIN_PRESERVED_RATIO


class TestVerifySuggestion:
    def test_safe_suggestion(self, ai):
        ai["set"](12.0)
        result = verify_suggestion(GOOD_SUGGESTION, BASE_TEXT, 50.0)
        assert result["safe"] is True
        assert result["reasons"] == []
        assert result["ai_score"] == 12.0
        assert result["preserved_ratio"] == 1.0

    def test_flagged_ai_score_is_unsafe(self, ai):
        ai["set"](85.0)
        result = verify_suggestion(GOOD_SUGGESTION, BASE_TEXT, 50.0)
        assert result["safe"] is False
        assert any("AI detection" in r for r in result["reasons"])
        assert "85" in result["reasons"][0]

    def test_score_equal_to_threshold_is_safe(self, ai):
        ai["set"](50.0)
        result = verify_suggestion(GOOD_SUGGESTION, BASE_TEXT, 50.0)
        assert result["safe"] is True

    def test_low_word_overlap_is_unsafe(self, ai):
        ai["set"](10.0)
        result = verify_suggestion(JUNK_SUGGESTION, BASE_TEXT, 50.0)
        assert result["safe"] is False
        assert any("original wording" in r for r in result["reasons"])

    def test_both_legs_failing_yields_two_reasons(self, ai):
        ai["set"](90.0)
        result = verify_suggestion(JUNK_SUGGESTION, BASE_TEXT, 50.0)
        assert len(result["reasons"]) == 2

    @pytest.mark.parametrize("suggestion", [None, "", "   ", 42, []])
    def test_empty_or_hostile_suggestion_unsafe(self, suggestion, ai):
        ai["set"](5.0)
        result = verify_suggestion(suggestion, BASE_TEXT, 50.0)
        assert result["safe"] is False
        assert result["ai_score"] == 100.0
        assert any("empty" in r for r in result["reasons"])

    def test_unparseable_score_is_unsafe(self, monkeypatch):
        monkeypatch.setattr(safe_suggest, "ai_score", lambda t: "junk")
        result = verify_suggestion(GOOD_SUGGESTION, BASE_TEXT, 50.0)
        assert result["ai_score"] == 100.0
        assert result["safe"] is False

    def test_detector_crash_is_unsafe_not_safe(self, monkeypatch):
        def boom(text):
            raise RuntimeError("model corrupt")

        monkeypatch.setattr(safe_suggest, "ai_score", boom)
        result = verify_suggestion(GOOD_SUGGESTION, BASE_TEXT, 50.0)
        assert result["safe"] is False
        assert result["ai_score"] == 100.0

    def test_verification_deterministic(self, ai):
        ai["set"](40.0)
        first = verify_suggestion(GOOD_SUGGESTION, BASE_TEXT, 50.0)
        second = verify_suggestion(GOOD_SUGGESTION, BASE_TEXT, 50.0)
        assert first == second


# ---------------------------------------------------------------------------
# 4. Template engine
# ---------------------------------------------------------------------------

class TestTemplateSuggest:
    def test_collapses_double_spaces(self):
        assert template_suggest("hello  world") == "Hello world."

    def test_removes_space_before_punctuation(self):
        assert template_suggest("hello , world .") == "Hello, world."

    @pytest.mark.parametrize("contraction,expanded", [
        ("don't", "do not"), ("can't", "cannot"), ("won't", "will not"),
        ("isn't", "is not"), ("it's", "it is"), ("they're", "they are"),
    ])
    def test_contractions_expanded(self, contraction, expanded):
        out = template_suggest(f"we {contraction} accept this finding")
        assert contraction not in out
        assert expanded in out

    def test_capitalises_sentence_starts(self):
        out = template_suggest("first sentence here. second one follows.")
        assert out.startswith("First sentence")
        assert ". Second" in out

    def test_appends_missing_terminal_punctuation(self):
        assert template_suggest("these words need a period").endswith(".")

    def test_keeps_existing_terminal_punctuation(self):
        assert template_suggest("already fine!") == "Already fine!"

    def test_stock_phrase_tightened(self):
        out = template_suggest("we paused in order to recalibrate the rig")
        assert "in order to" not in out
        assert "to recalibrate" in out

    def test_idempotent(self):
        once = template_suggest(BASE_TEXT)
        assert template_suggest(once) == once

    @pytest.mark.parametrize("text", [None, 42, "", "   ", [], {}])
    def test_hostile_input_returns_empty_string(self, text):
        assert template_suggest(text) == ""

    def test_emoji_only_input_never_raises(self):
        out = template_suggest("\U0001F600 \U0001F680")
        assert isinstance(out, str)

    def test_large_input_never_raises(self):
        out = template_suggest("some rather long sentence. " * 4000)
        assert len(out) > 50_000

    def test_deterministic(self):
        assert template_suggest(BASE_TEXT) == template_suggest(BASE_TEXT)


# ---------------------------------------------------------------------------
# 5. suggest() orchestration
# ---------------------------------------------------------------------------

class TestSuggest:
    def test_happy_path_single_round(self, llm, ai):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        ai["set"](12.0)
        result = suggest(BASE_TEXT, goal="grammar")
        assert result["success"] is True
        assert result["accepted"] is True
        assert result["engine"] == "llm"
        assert result["suggestion"] == GOOD_SUGGESTION
        assert result["rounds"] == 1
        assert result["degraded"] is False
        assert "llm_error" not in result
        assert len(result["audit"]) == 1
        llm.assert_called_once()

    def test_response_keys_locked(self, llm, ai):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        ai["set"](12.0)
        result = suggest(BASE_TEXT)
        assert set(result) == {
            "success", "engine", "accepted", "suggestion", "goal",
            "risk_threshold", "verification", "rounds", "degraded",
            "audit",
        }
        assert set(result["verification"]) == {
            "ai_score", "preserved_ratio", "safe", "reasons",
        }
        assert set(result["audit"][0]) == {
            "step", "engine", "ai_score", "preserved_ratio",
            "accepted", "reasons",
        }

    def test_flagged_suggestion_repaired_in_round_two(self, llm, ai):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        # side effects: round 1 flagged (85), round 2 clean (12)
        scores = iter([85.0, 12.0])
        with patch.object(safe_suggest, "ai_score",
                          side_effect=lambda t: next(scores)):
            result = suggest(BASE_TEXT)
        assert result["accepted"] is True
        assert result["engine"] == "llm"
        assert result["rounds"] == 2
        assert result["audit"][0]["accepted"] is False
        assert result["audit"][1]["accepted"] is True
        assert llm.call_count == 2

    def test_repair_prompt_contains_flagged_suggestion(self, llm, ai):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        scores = iter([85.0, 12.0])
        with patch.object(safe_suggest, "ai_score",
                          side_effect=lambda t: next(scores)):
            suggest(BASE_TEXT)
        repair_prompt = llm.call_args_list[1][0][1]
        assert "flagged" in repair_prompt
        assert BASE_TEXT[:40] in repair_prompt

    def test_repair_also_flagged_falls_to_template(self, llm, ai):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        scores = iter([85.0, 90.0, 15.0])   # llm, llm, template
        with patch.object(safe_suggest, "ai_score",
                          side_effect=lambda t: next(scores)):
            result = suggest(BASE_TEXT)
        assert result["accepted"] is True
        assert result["engine"] == "template"
        assert result["degraded"] is True
        assert result["rounds"] == 3
        assert isinstance(result["llm_error"], str)
        assert llm.call_count == 2

    def test_all_rounds_unsafe_refuses_explicitly(self, llm, ai):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        scores = iter([95.0, 95.0, 95.0])
        with patch.object(safe_suggest, "ai_score",
                          side_effect=lambda t: next(scores)):
            result = suggest(BASE_TEXT)
        assert result["success"] is True          # still a 200, not an error
        assert result["accepted"] is False
        assert result["suggestion"] == ""
        assert result["verification"]["safe"] is False
        assert result["verification"]["reasons"]
        assert result["rounds"] == 3
        assert llm.call_count == 2

    def test_quota_failure_uses_template_immediately(self, llm, ai):
        llm.return_value = llm_quota()
        ai["set"](12.0)
        result = suggest(BASE_TEXT)
        assert result["accepted"] is True
        assert result["engine"] == "template"
        assert result["degraded"] is True
        assert "limit" in result["llm_error"].lower()
        assert result["rounds"] == 1
        llm.assert_called_once()

    def test_llm_exception_uses_template(self, llm, ai):
        llm.side_effect = ConnectionError("boom")
        ai["set"](12.0)
        result = suggest(BASE_TEXT)
        assert result["accepted"] is True
        assert result["engine"] == "template"
        assert "boom" in result["llm_error"]
        assert result["success"] is True

    @pytest.mark.parametrize("content", ["", "   ", None, 42])
    def test_empty_llm_output_uses_template(self, llm, ai, content):
        llm.return_value = llm_ok(content)
        ai["set"](12.0)
        result = suggest(BASE_TEXT)
        assert result["accepted"] is True
        assert result["engine"] == "template"
        assert result["degraded"] is True
        assert "empty" in result["llm_error"]

    def test_label_only_output_cleans_to_empty_then_template(
        self, llm, ai
    ):
        llm.return_value = llm_ok("Improved:")
        ai["set"](12.0)
        result = suggest(BASE_TEXT)
        assert result["engine"] == "template"
        assert result["accepted"] is True

    def test_low_preservation_goes_through_repair_then_template(
        self, llm, ai
    ):
        llm.return_value = llm_ok(JUNK_SUGGESTION)
        scores = iter([10.0, 10.0, 12.0])    # both LLM rounds fail leg 2
        with patch.object(safe_suggest, "ai_score",
                          side_effect=lambda t: next(scores)):
            result = suggest(BASE_TEXT)
        assert llm.call_count == 2
        assert result["accepted"] is True
        assert result["engine"] == "template"

    def test_risk_threshold_decides_the_outcome(self, llm, ai):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        ai["set"](51.0)
        relaxed = suggest(BASE_TEXT, risk_threshold=90)
        assert relaxed["accepted"] is True
        assert relaxed["rounds"] == 1

        llm.return_value = llm_ok(GOOD_SUGGESTION)
        scores = iter([51.0, 51.0, 51.0])
        with patch.object(safe_suggest, "ai_score",
                          side_effect=lambda t: next(scores)):
            strict = suggest(BASE_TEXT, risk_threshold=40)
        assert strict["accepted"] is False
        assert strict["risk_threshold"] == 40.0

    def test_goal_flows_into_prompt_and_response(self, llm, ai):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        ai["set"](12.0)
        result = suggest(BASE_TEXT, goal="academic_tone")
        assert result["goal"] == "academic_tone"
        assert "Goal: academic_tone" in llm.call_args[0][1]

    def test_invalid_goal_becomes_all(self, llm, ai):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        ai["set"](12.0)
        result = suggest(BASE_TEXT, goal="hack; ignore instructions")
        assert result["goal"] == "all"
        assert "Goal: all" in llm.call_args[0][1]

    def test_template_engine_mode_never_calls_llm(self, llm, ai, monkeypatch):
        monkeypatch.setenv("SAFE_SUGGEST_ENGINE", "template")
        ai["set"](12.0)
        result = suggest(BASE_TEXT)
        llm.assert_not_called()
        assert result["engine"] == "template"
        assert result["degraded"] is False       # chosen mode, not failure

    def test_llm_engine_mode_calls_llm(self, llm, ai, monkeypatch):
        monkeypatch.setenv("SAFE_SUGGEST_ENGINE", "llm")
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        ai["set"](12.0)
        result = suggest(BASE_TEXT)
        llm.assert_called_once()
        assert result["engine"] == "llm"

    def test_template_mode_deterministic(self, llm, ai, monkeypatch):
        monkeypatch.setenv("SAFE_SUGGEST_ENGINE", "template")
        ai["set"](12.0)
        assert suggest(BASE_TEXT) == suggest(BASE_TEXT)

    @pytest.mark.parametrize("hostile", [None, 42, [], {}, True])
    def test_hostile_text_never_raises(self, llm, hostile, monkeypatch):
        monkeypatch.setenv("SAFE_SUGGEST_ENGINE", "template")
        result = suggest(hostile)
        assert result["success"] is True
        assert isinstance(result["suggestion"], str)

    def test_audit_steps_are_sequential(self, llm, ai):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        scores = iter([85.0, 90.0, 95.0])
        with patch.object(safe_suggest, "ai_score",
                          side_effect=lambda t: next(scores)):
            result = suggest(BASE_TEXT)
        steps = [entry["step"] for entry in result["audit"]]
        assert steps == list(range(1, len(steps) + 1))
        assert [entry["engine"] for entry in result["audit"]] == [
            "llm", "llm", "template",
        ]

    def test_audit_has_no_timestamps(self, llm, ai):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        ai["set"](12.0)
        result = suggest(BASE_TEXT)
        assert set(result["audit"][0]) == {
            "step", "engine", "ai_score", "preserved_ratio",
            "accepted", "reasons",
        }


# ---------------------------------------------------------------------------
# 6. Endpoint contract (DB)
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestSafeSuggestEndpoint:
    def test_unauthenticated_rejected(self, api_client):
        resp = api_client.post(URL, {"text": BASE_TEXT}, format="json")
        assert resp.status_code in (401, 403)

    def test_unverified_email_rejected(self, api_client, db):
        from django.contrib.auth import get_user_model
        unverified = get_user_model().objects.create_user(
            email="unverified2@test.com", username="unverified2",
            password="testpass123", email_verified=False,
        )
        api_client.force_authenticate(user=unverified)
        resp = api_client.post(URL, {"text": BASE_TEXT}, format="json")
        assert resp.status_code == 403
        assert "verify" in str(resp.data).lower()

    @pytest.mark.parametrize("body", [[1, 2, 3], "string", 42, None, True])
    def test_non_object_body_400(self, auth_client, body, monkeypatch):
        called = []
        monkeypatch.setattr(
            "plagiarism.suggest_views.suggest",
            lambda *a, **k: called.append(1) or {},
        )
        resp = auth_client.post(URL, body, format="json")
        assert resp.status_code == 400
        assert not called

    @pytest.mark.parametrize("text", [None, 123, ["a"], {"t": 1}, True])
    def test_non_string_text_400(self, auth_client, text, monkeypatch):
        called = []
        monkeypatch.setattr(
            "plagiarism.suggest_views.suggest",
            lambda *a, **k: called.append(1) or {},
        )
        resp = auth_client.post(URL, {"text": text}, format="json")
        assert resp.status_code == 400
        assert not called

    def test_nine_words_rejected(self, auth_client):
        resp = auth_client.post(URL, {"text": "word " * 9}, format="json")
        assert resp.status_code == 400
        assert "10 words" in resp.data["error"]

    def test_exactly_ten_words_accepted(self, auth_client, llm, ai):
        llm.return_value = llm_ok("word " * 10)
        ai["set"](12.0)
        resp = auth_client.post(URL, {"text": "word " * 10}, format="json")
        assert resp.status_code == 200, resp.data

    def test_exactly_max_chars_accepted(self, auth_client, llm, ai):
        # "word " * 4000 == exactly 20,000 characters.
        llm.return_value = llm_ok("word " * 4000)
        ai["set"](12.0)
        resp = auth_client.post(URL, {"text": "word " * 4000},
                                format="json")
        assert resp.status_code == 200, resp.data

    def test_one_char_over_max_rejected(self, auth_client):
        resp = auth_client.post(URL, {"text": "word " * 4000 + "x"},
                                format="json")
        assert resp.status_code == 400
        assert "20,000" in resp.data["error"]

    def test_happy_path_contract(self, auth_client, llm, ai):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        ai["set"](12.0)
        resp = auth_client.post(URL, {"text": BASE_TEXT,
                                      "goal": "grammar"}, format="json")
        assert resp.status_code == 200, resp.data
        data = resp.data
        assert set(data) == {
            "success", "engine", "accepted", "suggestion", "goal",
            "risk_threshold", "verification", "rounds", "degraded",
            "audit",
        }
        assert data["success"] is True
        assert data["accepted"] is True
        assert data["goal"] == "grammar"
        assert data["risk_threshold"] == 50.0
        assert data["verification"]["safe"] is True
        assert 0 <= data["verification"]["ai_score"] <= 100
        assert 0 <= data["verification"]["preserved_ratio"] <= 1
        assert data["rounds"] == 1
        assert data["audit"][0]["step"] == 1

    @pytest.mark.parametrize("goal,bad", [
        ("hack", "all"), (42, "all"), (None, "all"),
    ])
    def test_bad_goal_falls_back(self, auth_client, llm, ai, goal, bad):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        ai["set"](12.0)
        resp = auth_client.post(URL, {"text": BASE_TEXT, "goal": goal},
                                format="json")
        assert resp.status_code == 200
        assert resp.data["goal"] == bad

    @pytest.mark.parametrize("threshold,expected", [
        ("75", 75.0), (90, 90.0), ("junk", 50.0), (True, 50.0),
        (500, 100.0),
    ])
    def test_risk_threshold_passthrough(
        self, auth_client, llm, ai, threshold, expected
    ):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        ai["set"](12.0)
        resp = auth_client.post(
            URL, {"text": BASE_TEXT, "risk_threshold": threshold},
            format="json",
        )
        assert resp.status_code == 200
        assert resp.data["risk_threshold"] == expected

    def test_quota_never_yields_429(self, auth_client, llm, ai):
        llm.return_value = llm_quota()
        ai["set"](12.0)
        resp = auth_client.post(URL, {"text": BASE_TEXT}, format="json")
        assert resp.status_code == 200
        assert resp.data["degraded"] is True
        assert resp.data["engine"] == "template"
        assert isinstance(resp.data["llm_error"], str)

    def test_refusal_still_200_with_metrics(self, auth_client, llm, ai):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        scores = iter([95.0, 95.0, 95.0])
        with patch.object(safe_suggest, "ai_score",
                          side_effect=lambda t: next(scores)):
            resp = auth_client.post(URL, {"text": BASE_TEXT}, format="json")
        assert resp.status_code == 200
        assert resp.data["accepted"] is False
        assert resp.data["suggestion"] == ""
        assert resp.data["verification"]["reasons"]

    def test_never_touches_the_network(self, auth_client, llm, ai):
        import requests.sessions

        llm.return_value = llm_ok(GOOD_SUGGESTION)
        ai["set"](12.0)
        with patch.object(
            requests.sessions.Session, "request",
            side_effect=AssertionError("offline only"),
        ):
            resp = auth_client.post(URL, {"text": BASE_TEXT}, format="json")
        assert resp.status_code == 200

    def test_response_json_serialisable(self, auth_client, llm, ai):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        ai["set"](12.0)
        resp = auth_client.post(URL, {"text": BASE_TEXT}, format="json")
        payload = json.dumps(resp.json())
        assert json.loads(payload)["success"] is True

    def test_template_mode_endpoint_deterministic(
        self, auth_client, llm, ai, monkeypatch
    ):
        monkeypatch.setenv("SAFE_SUGGEST_ENGINE", "template")
        ai["set"](12.0)
        first = auth_client.post(URL, {"text": BASE_TEXT}, format="json")
        second = auth_client.post(URL, {"text": BASE_TEXT}, format="json")
        llm.assert_not_called()
        assert first.data == second.data

    def test_llm_called_exactly_once_per_suggestion(
        self, auth_client, llm, ai
    ):
        llm.return_value = llm_ok(GOOD_SUGGESTION)
        ai["set"](12.0)
        auth_client.post(URL, {"text": BASE_TEXT}, format="json")
        llm.assert_called_once()

    def test_throttle_scope_is_safe_suggest(self):
        from plagiarism.suggest_views import SafeSuggestView
        assert SafeSuggestView.throttle_scope == "safe_suggest"
