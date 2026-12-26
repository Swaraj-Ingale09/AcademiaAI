"""Extreme-condition tests for the LanguageTool hybrid grammar engine.

Production motivation (Dec 2026 audit): the grammar check ran ONLY on the
LLM — seconds of latency, Groq quota per call, and a score that drifted
between identical calls. LanguageTool is free, deterministic and fast, so
the shipped default ``GRAMMAR_ENGINE=hybrid`` tries LT first.

Contracts locked here:
  1. Default engine is ``hybrid``; garbage env values never select an
     unknown engine.
  2. Chunking at 18K chars is EXACT: chunks concatenate back to the
     original, end on sentence boundaries where possible, and issue
     offsets are mapped back to the ORIGINAL text (frontend highlights
     with them directly).
  3. Every upstream shape — 429 storms, 5xx, timeouts, malformed JSON,
     null matches, hostile offsets — degrades to a clean success:False or
     a clamped issue list. Never an exception out of ``check()``.
  4. Score is deterministic (fixed per-severity deductions, floored at 0)
     and corrected_text applies fixes without corrupting overlapping
     spans.
  5. Routing: hybrid falls back to the LLM when LT fails (including a
     raising engine), ``languagetool`` mode never calls the LLM, ``llm``
     mode never calls LT — and both paths expose the IDENTICAL contract.
"""

import pytest
from unittest.mock import patch

import requests

from services import languagetool
from services.languagetool import (
    MAX_CHUNK_CHARS,
    chunk_text,
    check as lt_check,
    compute_score,
    apply_replacements,
)
from services.groq_service import check_grammar, grammar_engine

SENT = "This is a perfectly valid sentence number {i}. "


class FakeResp:
    def __init__(self, status_code=200, payload=None, malformed=False, headers=None):
        self.status_code = status_code
        self._payload = payload
        self._malformed = malformed
        self.headers = headers or {}

    def json(self):
        if self._malformed:
            raise ValueError("not json")
        return self._payload


def matches_resp(matches):
    return FakeResp(200, {"matches": matches})


def lt_match(offset, length, category="GRAMMAR", message="Bad grammar.",
             replacements=None, rule_extra=None):
    rule = {"id": "R1", "category": {"id": category, "name": category.title()},
            "description": "Rule description."}
    if rule_extra:
        rule.update(rule_extra)
    return {
        "message": message,
        "offset": offset,
        "length": length,
        "replacements": replacements if replacements is not None else [{"value": "fixed"}],
        "rule": rule,
    }


@pytest.fixture(autouse=True)
def lt_defaults(monkeypatch):
    """LanguageTool tests run against a patched endpoint, never the real one."""
    monkeypatch.setenv("GRAMMAR_ENGINE", "hybrid")
    monkeypatch.delenv("LANGUAGETOOL_URL", raising=False)
    monkeypatch.delenv("LANGUAGETOOL_API_KEY", raising=False)
    sleeps = []
    monkeypatch.setattr("services.languagetool.time.sleep", sleeps.append)
    return sleeps


# ---------------------------------------------------------------------------
# 1. Chunking (the offset map the frontend depends on)
# ---------------------------------------------------------------------------


class TestChunking:
    def test_short_text_is_single_chunk_at_zero(self):
        assert chunk_text("Hello there.") == [("Hello there.", 0)]

    def test_text_exactly_at_limit_is_single_chunk(self):
        text = "a" * MAX_CHUNK_CHARS
        assert chunk_text(text) == [(text, 0)]

    def test_long_text_chunks_cover_original_exactly(self):
        text = "".join(SENT.format(i=i) for i in range(4000))  # ~190K chars
        chunks = chunk_text(text)
        assert len(chunks) > 1
        assert "".join(c for c, _ in chunks) == text  # no gaps/overlap
        for chunk, offset in chunks:
            assert len(chunk) <= MAX_CHUNK_CHARS
            assert text[offset:offset + len(chunk)] == chunk

    def test_chunk_offsets_are_monotonic_and_aligned(self):
        text = "".join(SENT.format(i=i) for i in range(4000))
        chunks = chunk_text(text)
        cursor = 0
        for chunk, offset in chunks:
            assert offset == cursor
            cursor += len(chunk)
        assert cursor == len(text)

    def test_chunks_break_on_sentence_boundaries(self):
        text = "".join(SENT.format(i=i) for i in range(4000))
        for chunk, _ in chunk_text(text)[:-1]:
            # every non-final chunk ends at a sentence terminator + space
            assert chunk[-1] == " " and chunk[-2] in ".!?"

    def test_text_with_no_boundaries_hard_cuts_without_hanging(self):
        text = "x" * (MAX_CHUNK_CHARS * 2 + 13)  # no spaces, no periods
        chunks = chunk_text(text)
        assert "".join(c for c, _ in chunks) == text
        assert all(len(c) <= MAX_CHUNK_CHARS for c, _ in chunks)

    def test_nonpositive_max_falls_back_to_default(self):
        text = "y" * (MAX_CHUNK_CHARS + 10)
        assert len(chunk_text(text, max_chars=0)) > 1
        assert len(chunk_text(text, max_chars=-5)) > 1

    def test_whitespace_only_text_short_circuits_no_http(self):
        with patch("services.languagetool.requests.post") as post:
            result = lt_check("   \n\t  ")
        post.assert_not_called()
        assert result["success"] is True and result["score"] == 100.0

    def test_empty_text_short_circuits_no_http(self):
        with patch("services.languagetool.requests.post") as post:
            result = lt_check("")
        post.assert_not_called()
        assert result["success"] is True and result["issues"] == []


# ---------------------------------------------------------------------------
# 2. HTTP behaviour (URL/key/retry/errors)
# ---------------------------------------------------------------------------


class TestLanguageToolHttp:
    def test_default_url_used_when_env_unset(self):
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([])) as post:
            lt_check("Some sentence to check here.")
        assert post.call_args.args[0] == languagetool.DEFAULT_LANGUAGETOOL_URL

    def test_url_env_override_read_at_call_time(self, monkeypatch):
        monkeypatch.setenv("LANGUAGETOOL_URL", "https://lt.internal/v2/check")
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([])) as post:
            lt_check("Some sentence to check here.")
        assert post.call_args.args[0] == "https://lt.internal/v2/check"

    def test_no_api_key_means_no_apikey_param(self):
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([])) as post:
            lt_check("Some sentence to check here.")
        assert "apiKey" not in post.call_args.kwargs["data"]

    def test_api_key_sent_as_official_form_param(self, monkeypatch):
        monkeypatch.setenv("LANGUAGETOOL_API_KEY", "lt_premium_key")
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([])) as post:
            lt_check("Some sentence to check here.")
        data = post.call_args.kwargs["data"]
        assert data["apiKey"] == "lt_premium_key"
        assert data["language"] == "en-US"
        assert data["text"] == "Some sentence to check here."

    def test_user_agent_header_present(self):
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([])) as post:
            lt_check("Some sentence to check here.")
        assert "AcademiaAI" in post.call_args.kwargs["headers"]["User-Agent"]

    def test_429_retries_once_then_succeeds(self, lt_defaults):
        responses = [FakeResp(429, headers={"Retry-After": "3"}),
                     matches_resp([])]
        with patch("services.languagetool.requests.post",
                   side_effect=responses) as post:
            result = lt_check("Some sentence to check here.")
        assert post.call_count == 2
        assert lt_defaults == [3.0]  # respected Retry-After
        assert result["success"] is True

    def test_persistent_429_is_clean_failure(self, lt_defaults):
        with patch("services.languagetool.requests.post",
                   return_value=FakeResp(429)) as post:
            result = lt_check("Some sentence to check here.")
        assert post.call_count == 2  # initial + one retry
        assert result["success"] is False
        assert "429" in result["error"]
        assert result["issues"] == [] and result["score"] == 0

    @pytest.mark.parametrize("status", [400, 401, 500, 503])
    def test_non_200_is_clean_failure(self, status):
        with patch("services.languagetool.requests.post",
                   return_value=FakeResp(status)) as post:
            result = lt_check("Some sentence to check here.")
        assert post.call_count == 1  # only 429 earns a retry
        assert result["success"] is False
        assert str(status) in result["error"]

    def test_timeout_is_clean_failure(self):
        with patch("services.languagetool.requests.post",
                   side_effect=requests.exceptions.Timeout("slow")):
            result = lt_check("Some sentence to check here.")
        assert result["success"] is False
        assert "unreachable" in result["error"].lower()

    def test_connection_error_is_clean_failure(self):
        with patch("services.languagetool.requests.post",
                   side_effect=requests.exceptions.ConnectionError("down")):
            result = lt_check("Some sentence to check here.")
        assert result["success"] is False

    def test_malformed_json_is_clean_failure(self):
        with patch("services.languagetool.requests.post",
                   return_value=FakeResp(200, malformed=True)):
            result = lt_check("Some sentence to check here.")
        assert result["success"] is False
        assert "malformed" in result["error"].lower()

    @pytest.mark.parametrize("payload", [
        {},                       # missing matches
        {"matches": None},        # null
        {"matches": "nope"},      # wrong type
        {"matches": [None, 42]},  # junk entries
        "string root",            # wrong root type
    ])
    def test_hostile_but_valid_json_degrades_to_zero_issues(self, payload):
        with patch("services.languagetool.requests.post",
                   return_value=FakeResp(200, payload)):
            result = lt_check("Some sentence to check here.")
        assert result["success"] is True
        assert result["issues"] == []
        assert result["score"] == 100.0

    def test_multi_chunk_sends_each_slice_and_maps_offsets(self, monkeypatch):
        monkeypatch.setattr(languagetool, "MAX_CHUNK_CHARS", 100)
        text = ("Sentence one is here. " * 10)  # >100 chars, sentence ends
        chunks = chunk_text(text, max_chars=100)
        assert len(chunks) >= 2

        # One match per chunk: local offset 3 in the first chunk, 5 elsewhere
        responses = [
            matches_resp([lt_match(3 if i == 0 else 5, 4,
                                   category="TYPOS" if i == 0 else "GRAMMAR")])
            for i in range(len(chunks))
        ]
        with patch("services.languagetool.requests.post",
                   side_effect=responses) as post:
            result = lt_check(text)

        assert post.call_count == len(chunks)
        sent_texts = [c.kwargs["data"]["text"] for c in post.call_args_list]
        assert sent_texts == [c for c, _ in chunks]
        # Offsets are mapped back to the ORIGINAL text
        assert result["issues"][0]["position_start"] == 3
        assert result["issues"][1]["position_start"] == chunks[1][1] + 5
        assert len(result["issues"]) == len(chunks)
        for issue in result["issues"]:
            assert issue["position_end"] <= len(text)
            assert text[issue["position_start"]:issue["position_end"]] \
                == issue["original"]


# ---------------------------------------------------------------------------
# 3. Match mapping, score, corrected text
# ---------------------------------------------------------------------------


class TestMapping:
    @pytest.mark.parametrize("category,expected_type", [
        ("TYPOS", "spelling"),
        ("MORFOLOGIK_RULE_EN_US", "spelling"),
        ("GRAMMAR", "grammar"),
        ("CASING", "grammar"),
        ("PUNCTUATION", "punctuation"),
        ("TYPOGRAPHY", "punctuation"),
        ("REDUNDANCY", "style"),
        ("STYLE", "style"),
        ("SOMETHING_NEW", "style"),   # unknown -> conservative default
    ])
    def test_category_maps_to_issue_type(self, category, expected_type):
        text = "Some sentence long enough here."
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([lt_match(0, 4, category=category)])):
            result = lt_check(text)
        assert result["issues"][0]["type"] == expected_type

    def test_category_name_falls_back_when_id_unknown(self):
        match = lt_match(0, 4, category="NEW_ID")
        match["rule"]["category"] = {"id": "NEW_ID", "name": "Possible Typo"}
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([match])):
            result = lt_check("Some sentence long enough here.")
        assert result["issues"][0]["type"] == "spelling"  # name says Typo

    @pytest.mark.parametrize("issue_type,severity", [
        ("grammar", "high"),
        ("spelling", "medium"),
        ("punctuation", "medium"),
        ("style", "low"),
    ])
    def test_severity_is_deterministic_per_type(self, issue_type, severity):
        assert languagetool.SEVERITY_BY_TYPE[issue_type] == severity

    @pytest.mark.parametrize("match,expect", [
        # (raw match kwargs extras, expected behaviour)
        ({"offset": "abc"}, {"start": 0}),          # unparseable offset
        ({"offset": -50}, {"start": 0}),            # negative offset
        ({"length": "NaN"}, {"length_ok": True}),   # unparseable length
        ({"offset": 99999, "length": 50}, {"clamped": True}),  # past EOF
        ({"length": 0}, {"zero_length": True}),     # zero-length match
    ])
    def test_hostile_offsets_are_clamped(self, match, expect):
        text = "Short sentence here."
        base = lt_match(5, 5)
        base.update(match)
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([base])):
            result = lt_check(text)
        issue = result["issues"][0]
        assert 0 <= issue["position_start"] <= len(text)
        assert issue["position_start"] <= issue["position_end"] <= len(text)
        if expect.get("clamped"):
            assert issue["position_end"] == len(text)
        if expect.get("zero_length"):
            assert issue["position_end"] == issue["position_start"]
        # original is always the true span of the ORIGINAL text
        assert text[issue["position_start"]:issue["position_end"]] \
            == issue["original"]

    def test_match_without_rule_or_replacements_still_maps(self):
        raw = {"message": "Something looks off.", "offset": 0, "length": 5}
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([raw])):
            result = lt_check("Some sentence long enough here.")
        issue = result["issues"][0]
        assert issue["type"] == "style"          # no rule -> default type
        assert issue["suggestion"] == ""
        assert issue["explanation"] == "Something looks off."

    def test_empty_message_falls_back_to_rule_description(self):
        match = lt_match(0, 4, message="")
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([match])):
            result = lt_check("Some sentence long enough here.")
        assert result["issues"][0]["explanation"] == "Rule description."

    def test_messageless_ruleless_match_gets_generic_explanation(self):
        raw = {"offset": 0, "length": 4}
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([raw])):
            result = lt_check("Some sentence long enough here.")
        assert result["issues"][0]["explanation"] == "LanguageTool suggestion"

    def test_suggestion_from_string_replacement_entry(self):
        match = lt_match(0, 4, replacements=["fixed-directly"])
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([match])):
            result = lt_check("Some sentence long enough here.")
        assert result["issues"][0]["suggestion"] == "fixed-directly"

    def test_issues_sorted_by_position(self):
        matches = [lt_match(15, 3), lt_match(2, 3), lt_match(8, 3)]
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp(matches)):
            result = lt_check("Some sentence long enough here.")
        starts = [i["position_start"] for i in result["issues"]]
        assert starts == sorted(starts)


class TestScoreAndCorrection:
    def test_no_issues_is_perfect_score(self):
        assert compute_score([]) == 100.0

    def test_score_is_deterministic(self):
        issues = [{"severity": "high"}, {"severity": "medium"}, {"severity": "low"}]
        assert compute_score(issues) == compute_score(list(issues))
        assert compute_score(issues) == 85.0  # 100 - 8 - 5 - 2

    def test_score_floors_at_zero(self):
        issues = [{"severity": "high"}] * 40  # 40 * 8 = 320 deduction
        assert compute_score(issues) == 0.0

    def test_unknown_severity_uses_medium_deduction(self):
        assert compute_score([{"severity": "weird"}]) == 95.0

    def test_corrected_text_applies_suggestions_reverse_order(self):
        text = "I is here and he go home."
        matches = [
            lt_match(2, 2, replacements=[{"value": "am"}]),     # "is"  -> "am"
            lt_match(17, 2, replacements=[{"value": "goes"}]),  # "go"  -> "goes"
        ]
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp(matches)):
            result = lt_check(text)
        assert result["corrected_text"] == "I am here and he goes home."

    def test_overlapping_fixes_never_corrupt_output(self):
        text = "abcdefghij"
        matches = [
            lt_match(0, 6, replacements=[{"value": "XXX"}]),
            lt_match(3, 6, replacements=[{"value": "YYYYY"}]),  # overlaps
        ]
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp(matches)):
            result = lt_check(text)
        # Reverse-order application: the later-starting fix lands first
        # (3..9 -> "YYYYY"), then the overlapping earlier one is skipped
        # instead of corrupting the string.
        assert result["corrected_text"] == "abcYYYYYj"
        assert len(result["corrected_text"]) == len("abcYYYYYj")

    def test_zero_suggestion_leaves_text_untouched(self):
        text = "Some sentence long enough here."
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([lt_match(0, 4, replacements=[])])):
            result = lt_check(text)
        assert result["corrected_text"] == text

    def test_apply_replacements_is_total_on_junk(self):
        assert apply_replacements("text", [None, {}, {"position_start": "x"}]) == "text"

    def test_score_recomputed_over_filtered_issues_only(self):
        text = "Some sentence long enough here."
        matches = [
            lt_match(0, 4, category="GRAMMAR"),   # high  -> 8
            lt_match(5, 4, category="STYLE"),     # low   -> 2
        ]
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp(matches)):
            standard = lt_check(text, mode="standard")
            basic = lt_check(text, mode="basic")
        assert len(standard["issues"]) == 2
        assert len(basic["issues"]) == 1           # style filtered out
        assert basic["issues"][0]["type"] == "grammar"
        assert basic["score"] == 92.0              # 100 - 8 (filtered set)
        assert standard["score"] == 90.0           # 100 - 8 - 2


# ---------------------------------------------------------------------------
# 4. GRAMMAR_ENGINE routing
# ---------------------------------------------------------------------------


class TestGrammarRouting:
    def test_default_engine_is_hybrid(self, monkeypatch):
        monkeypatch.delenv("GRAMMAR_ENGINE", raising=False)
        assert grammar_engine() == "hybrid"

    @pytest.mark.parametrize("value", ["llm", "languagetool", "HYBRID", "  llm "])
    def test_env_selects_engine_case_insensitively(self, monkeypatch, value):
        monkeypatch.setenv("GRAMMAR_ENGINE", value)
        assert grammar_engine() == value.strip().lower()

    @pytest.mark.parametrize("value", ["", "gpt", "LT", "hybrid-llm"])
    def test_garbage_engine_falls_back_to_hybrid(self, monkeypatch, value):
        monkeypatch.setenv("GRAMMAR_ENGINE", value)
        assert grammar_engine() == "hybrid"

    def test_hybrid_uses_languagetool_and_never_the_llm(self, monkeypatch):
        monkeypatch.setenv("GRAMMAR_ENGINE", "hybrid")
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([lt_match(0, 4)])), \
             patch("services.groq_service._call_groq") as llm:
            result = check_grammar("Some sentence long enough here.")
        llm.assert_not_called()
        assert result["success"] is True
        assert result["engine"] == "languagetool"
        for key in ("issues", "score", "corrected_text", "issue_count",
                    "duration_ms"):
            assert key in result

    def test_hybrid_falls_back_to_llm_when_lt_fails(self, monkeypatch):
        monkeypatch.setenv("GRAMMAR_ENGINE", "hybrid")
        llm_payload = {
            "success": True,
            "content": '{"issues": [], "score": 91, "corrected_text": "x"}',
            "duration_ms": 5,
            "model": "m",
        }
        with patch("services.languagetool.requests.post",
                   return_value=FakeResp(500)), \
             patch("services.groq_service._call_groq",
                   return_value=llm_payload) as llm:
            result = check_grammar("Some sentence long enough here.")
        llm.assert_called_once()
        assert result["success"] is True
        assert result["score"] == 91.0
        assert "engine" not in result  # LLM path unchanged

    def test_hybrid_falls_back_to_llm_when_lt_raises(self, monkeypatch):
        monkeypatch.setenv("GRAMMAR_ENGINE", "hybrid")
        llm_payload = {
            "success": True,
            "content": '{"issues": [], "score": 88, "corrected_text": "x"}',
            "duration_ms": 5,
            "model": "m",
        }
        with patch("services.languagetool.check",
                   side_effect=RuntimeError("boom")), \
             patch("services.groq_service._call_groq",
                   return_value=llm_payload) as llm:
            result = check_grammar("Some sentence long enough here.")
        llm.assert_called_once()
        assert result["success"] is True and result["score"] == 88.0

    def test_languagetool_mode_never_calls_the_llm(self, monkeypatch):
        monkeypatch.setenv("GRAMMAR_ENGINE", "languagetool")
        with patch("services.languagetool.requests.post",
                   return_value=FakeResp(500)), \
             patch("services.groq_service._call_groq") as llm:
            result = check_grammar("Some sentence long enough here.")
        llm.assert_not_called()
        assert result["success"] is False
        assert "500" in result["error"]
        assert result["issues"] == [] and result["score"] == 0

    def test_llm_mode_never_calls_languagetool(self, monkeypatch):
        monkeypatch.setenv("GRAMMAR_ENGINE", "llm")
        llm_payload = {
            "success": True,
            "content": '{"issues": [], "score": 77, "corrected_text": "x"}',
            "duration_ms": 5,
            "model": "m",
        }
        with patch("services.languagetool.check") as lt, \
             patch("services.groq_service._call_groq",
                   return_value=llm_payload) as llm:
            result = check_grammar("Some sentence long enough here.")
        lt.assert_not_called()
        llm.assert_called_once()
        assert result["success"] is True and result["score"] == 77.0

    def test_hybrid_quota_failure_from_llm_fallback_propagates(self, monkeypatch):
        monkeypatch.setenv("GRAMMAR_ENGINE", "hybrid")
        with patch("services.languagetool.requests.post",
                   return_value=FakeResp(500)), \
             patch("services.groq_service._call_groq",
                   return_value={"success": False,
                                 "error": "Daily AI request limit reached (100/day).",
                                 "quota_exceeded": True}):
            result = check_grammar("Some sentence long enough here.")
        assert result["success"] is False
        assert result["quota_exceeded"] is True  # view maps this to 429

    def test_both_engines_expose_the_identical_contract(self, monkeypatch):
        keys = {"success", "issues", "score", "corrected_text", "issue_count"}
        monkeypatch.setenv("GRAMMAR_ENGINE", "hybrid")
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([lt_match(0, 4)])):
            lt_result = check_grammar("Some sentence long enough here.")
        monkeypatch.setenv("GRAMMAR_ENGINE", "llm")
        llm_payload = {
            "success": True,
            "content": '{"issues": [], "score": 90, "corrected_text": "x"}',
            "duration_ms": 5,
            "model": "m",
        }
        with patch("services.groq_service._call_groq", return_value=llm_payload):
            llm_result = check_grammar("Some sentence long enough here.")
        assert keys.issubset(lt_result.keys())
        assert keys.issubset(llm_result.keys())
        assert isinstance(lt_result["score"], float)
        assert isinstance(llm_result["score"], float)


# ---------------------------------------------------------------------------
# 5. Endpoint contract with the hybrid engine live
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestGrammarEndpointHybrid:
    def test_grammar_endpoint_serves_languagetool_results(self, auth_client,
                                                          monkeypatch):
        monkeypatch.setenv("GRAMMAR_ENGINE", "hybrid")
        with patch("services.languagetool.requests.post",
                   return_value=matches_resp([
                       lt_match(0, 4, category="TYPOS",
                                replacements=[{"value": "This"}]),
                   ])):
            resp = auth_client.post(
                "/api/plagiarism/grammar/",
                {"text": "This sentence has a typo in it somewhere.",
                 "mode": "standard"},
                format="json",
            )
        assert resp.status_code == 200, resp.data
        assert resp.data["score"] <= 100.0
        assert resp.data["issue_count"] == 1

    def test_grammar_endpoint_429_when_llm_fallback_quota_denied(
        self, auth_client, monkeypatch
    ):
        monkeypatch.setenv("GRAMMAR_ENGINE", "hybrid")
        with patch("services.languagetool.requests.post",
                   return_value=FakeResp(500)), \
             patch("services.groq_service._call_groq",
                   return_value={"success": False,
                                 "error": "Daily AI request limit reached (100/day).",
                                 "quota_exceeded": True}):
            resp = auth_client.post(
                "/api/plagiarism/grammar/",
                {"text": "This sentence is long enough for the serializer.",
                 "mode": "standard"},
                format="json",
            )
        assert resp.status_code == 429
