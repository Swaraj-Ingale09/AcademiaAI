"""Extreme-condition tests for the AI Defense Assistant (plan feature #4).

Contracts locked here:
  1. ``generate_defense`` ALWAYS returns ``success: True`` with a usable
     markdown document. Quota denials, network failures, exceptions,
     unparseable model output and structurally-invalid JSON all degrade to
     the deterministic template — the endpoint never fails because the
     model was unavailable (so no 429/500 from this feature).
  2. LLM output is sanitised before it reaches a user: invented actions,
     hallucinated/boolean match ids, non-string questions and absurd
     string lengths are dropped or truncated.
  3. Scan data is bounded and type-safe: hostile rows (non-dict entries,
     missing ids, NaN/negative/absurd scores) never raise; prompts show at
     most MAX_PROMPT_MATCHES while ``match_count`` reports the TRUE total.
  4. ``recommend_action`` is a pure, total function over
     {cite, paraphrase, quote}.
  5. Endpoint: owner-only (other users get 404, indistinguishable from
     missing), unverified email 403, incomplete scans 400, malformed
     defense_text 400, everything else 200 with a document.
"""

import json
import math
import pytest
from types import SimpleNamespace
from unittest.mock import patch

from services.defense_assistant import (
    MAX_DEFENSE_CHARS,
    MAX_PROMPT_MATCHES,
    VALID_ACTIONS,
    _extract_json,
    _validate_analysis,
    collect_scan_context,
    generate_defense,
    recommend_action,
    render_markdown,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def stub_scan(**overrides):
    defaults = dict(
        document_name="essay.docx",
        original_text="body text",
        overall_score=42.0,
        ai_generated_score=18.0,
        word_count=1200,
        status="completed",
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def match_row(mid=1, **overrides):
    defaults = dict(
        id=mid,
        match_type="exact",
        similarity_score=92.0,
        source_title="Deep learning survey",
        source_url="https://example.org/paper",
        matched_text="Convolutional networks have transformed ...",
    )
    defaults.update(overrides)
    return defaults


def llm_ok(content_obj, **extra):
    payload = {"success": True, "content": content_obj
               if isinstance(content_obj, str) else json.dumps(content_obj),
               "duration_ms": 12, "model": "m"}
    payload.update(extra)
    return payload


VALID_LLM_JSON = {
    "summary": "One verbatim paragraph drives the score; everything else is fine.",
    "committee_questions": [
        {"question": "Paragraph 3 matches a published survey?",
         "counter": "Add an in-text citation with page number."},
        {"question": "How do you ensure all sources are cited?",
         "counter": "Cite-as-you-write workflow plus a final scanner pass."},
    ],
    "recommendations": [
        {"match_id": 1, "action": "quote",
         "rationale": "92% verbatim overlap requires direct quotation."},
    ],
}


@pytest.fixture
def llm():
    with patch("services.groq_service._call_groq") as m:
        yield m


# ---------------------------------------------------------------------------
# 1. recommend_action — pure heuristic
# ---------------------------------------------------------------------------

class TestRecommendAction:
    @pytest.mark.parametrize("mtype,sim,expected", [
        ("exact", 92.0, "quote"),      # verbatim -> quote+attribute
        ("exact", 85.0, "quote"),      # boundary inclusive
        ("exact", 84.9, "cite"),       # just under -> citation
        ("exact", 50.0, "cite"),
        ("exact", 10.0, "cite"),       # weak exact overlap: cite is enough
        ("paraphrased", 60.0, "paraphrase"),
        ("paraphrased", 49.9, "cite"),
        ("structural", 90.0, "paraphrase"),  # only EXACT earns quote
        ("partial", 30.0, "cite"),
        ("weird-type", 70.0, "paraphrase"),
        (None, 70.0, "paraphrase"),
    ])
    def test_table(self, mtype, sim, expected):
        assert recommend_action(mtype, sim) == expected

    @pytest.mark.parametrize("sim", [None, "abc", float("nan"), True, []])
    def test_hostile_similarity_falls_back_to_cite(self, sim):
        assert recommend_action("exact", sim) == "cite"

    def test_numeric_string_similarity_treated_as_hostile(self):
        # Even numeric strings are rejected up front: rows should carry
        # floats, and blanket float-parsing invites coercion surprises.
        assert recommend_action("exact", "92") == "cite"
        assert recommend_action("exact", "30") == "cite"

    def test_result_always_in_valid_actions(self):
        for mtype in ("exact", "paraphrased", "structural", "partial", "ai", None, 7):
            for sim in (-10, 0, 49, 50, 84, 85, 100, 1e9, None, "x"):
                assert recommend_action(mtype, sim) in VALID_ACTIONS


# ---------------------------------------------------------------------------
# 2. collect_scan_context — bounded + hostile-safe
# ---------------------------------------------------------------------------

class TestCollectScanContext:
    def test_happy_path(self):
        ctx = collect_scan_context(stub_scan(), [match_row(1), match_row(2)])
        assert ctx["document_name"] == "essay.docx"
        assert ctx["overall_score"] == 42.0
        assert ctx["match_count"] == 2
        assert ctx["matches"][0]["action"] in VALID_ACTIONS
        assert ctx["matches"][0]["similarity"] == 92.0

    def test_match_count_is_true_total_while_matches_are_bounded(self):
        rows = [match_row(i) for i in range(1, 51)]  # 50 matches
        ctx = collect_scan_context(stub_scan(), rows)
        assert len(ctx["matches"]) == MAX_PROMPT_MATCHES
        assert ctx["match_count"] == 50

    @pytest.mark.parametrize("bad", [
        None, "junk", 42, 3.14, [1, 2], {"no": "id"},
    ])
    def test_hostile_match_rows_are_skipped_not_raised(self, bad):
        ctx = collect_scan_context(stub_scan(), [bad, match_row(5)])
        assert [m["id"] for m in ctx["matches"]] == [5]

    @pytest.mark.parametrize("bad_id", [None, "x", True, False, 3.7])
    def test_non_int_or_bool_ids_skipped(self, bad_id):
        # True/False are int subclasses — must NOT be accepted as ids 1/0.
        ctx = collect_scan_context(stub_scan(), [match_row(bad_id)])
        assert ctx["matches"] == []

    @pytest.mark.parametrize("sim", [None, "abc", float("nan"), -50, 5000])
    def test_similarity_clamped_or_zeroed(self, sim):
        ctx = collect_scan_context(
            stub_scan(), [match_row(1, similarity_score=sim)]
        )
        value = ctx["matches"][0]["similarity"]
        assert 0.0 <= value <= 100.0

    def test_scores_clamped_and_nan_safe(self):
        scan = stub_scan(overall_score=float("nan"),
                         ai_generated_score=5000.0,
                         word_count="lots")
        ctx = collect_scan_context(scan, [])
        assert ctx["overall_score"] == 0.0        # NaN -> 0
        assert ctx["ai_generated_score"] == 100.0  # clamped
        assert ctx["word_count"] == 0              # junk -> default

    @pytest.mark.parametrize("name", [None, 123, ["a"], "   "])
    def test_document_name_never_empty_or_non_string(self, name):
        ctx = collect_scan_context(stub_scan(document_name=name), [])
        assert isinstance(ctx["document_name"], str)
        assert ctx["document_name"].strip() != ""

    def test_huge_fields_truncated(self):
        ctx = collect_scan_context(
            stub_scan(),
            [match_row(1, source_title="T" * 10_000,
                       matched_text="S" * 50_000)],
        )
        assert len(ctx["matches"][0]["title"]) <= 300
        assert len(ctx["matches"][0]["snippet"]) <= 300

    def test_scans_with_zero_matches_produce_empty_match_list(self):
        ctx = collect_scan_context(stub_scan(), [])
        assert ctx["matches"] == [] and ctx["match_count"] == 0


# ---------------------------------------------------------------------------
# 3. _extract_json — tolerant parser
# ---------------------------------------------------------------------------

class TestExtractJson:
    def test_plain_object(self):
        assert _extract_json('{"a": 1}') == {"a": 1}

    def test_fenced_json(self):
        content = '```json\n{"summary": "ok"}\n```'
        assert _extract_json(content) == {"summary": "ok"}

    def test_fence_without_language_tag(self):
        assert _extract_json('```\n{"x": 2}\n```') == {"x": 2}

    def test_prose_around_object(self):
        content = 'Sure! Here is the JSON you asked for:\n{"q": "yes"}\nHope that helps.'
        assert _extract_json(content) == {"q": "yes"}

    def test_braces_inside_strings_do_not_confuse_parser(self):
        # Source literal '{\\"' -> content '{\"' -> JSON decodes '\"' -> '"'
        content = 'noise {"a": "value with } brace and {\\" quote"} tail'
        assert _extract_json(content) == {
            "a": 'value with } brace and {" quote'
        }

    def test_malformed_first_object_falls_through_to_second(self):
        content = '{"broken": , "x": } then {"summary": "ok"}'
        assert _extract_json(content) == {"summary": "ok"}

    def test_nested_objects(self):
        content = '{"outer": {"inner": {"deep": true}}}'
        assert _extract_json(content) == {"outer": {"inner": {"deep": True}}}

    @pytest.mark.parametrize("junk", [
        "", "   ", None, 42, [], "no json here",
        '{"unclosed": ', "[1, 2, 3]", '"just a string"',
        "{not valid json}", '{"a": 1',  # truncated
    ])
    def test_garbage_returns_none(self, junk):
        assert _extract_json(junk) is None

    def test_unicode_and_escapes_survive(self):
        content = r'{"q": "café \"quoted\" \u00e9"}'
        parsed = _extract_json(content)
        assert parsed["q"] == 'café "quoted" é'


# ---------------------------------------------------------------------------
# 4. _validate_analysis — sanitisation of model output
# ---------------------------------------------------------------------------

class TestValidateAnalysis:
    @pytest.fixture
    def ctx(self):
        return collect_scan_context(stub_scan(), [match_row(1), match_row(2)])

    def test_valid_output_passes_through(self, ctx):
        out = _validate_analysis(VALID_LLM_JSON, ctx)
        assert out is not None
        assert len(out["committee_questions"]) == 2
        assert out["recommendations"][0]["action"] == "quote"
        assert out["recommendations"][0]["match_id"] == 1

    @pytest.mark.parametrize("raw", [
        None, [], "x", 42, {"committee_questions": "not-a-list",
                            "recommendations": []},
        {"committee_questions": [], "recommendations": "nope"},
        {"committee_questions": [], "recommendations": []},  # empty both
    ])
    def test_structurally_invalid_returns_none(self, ctx, raw):
        assert _validate_analysis(raw, ctx) is None

    def test_invented_action_dropped_valid_kept(self, ctx):
        raw = {"summary": "s", "committee_questions": [], "recommendations": [
            {"match_id": 1, "action": "delete-everything", "rationale": "x"},
            {"match_id": 1, "action": "QUOTE", "rationale": "ok"},
        ]}
        out = _validate_analysis(raw, ctx)
        assert out is not None
        assert [r["action"] for r in out["recommendations"]] == ["quote"]
        assert out["recommendations"][0]["rationale"] == "ok"  # case-folded

    def test_hallucinated_match_id_dropped(self, ctx):
        raw = {"summary": "s", "committee_questions": [], "recommendations": [
            {"match_id": 999, "action": "cite", "rationale": "ghost"},
            {"match_id": "1", "action": "cite", "rationale": "string id"},
        ]}
        # Every rec invalid + no questions -> nothing survives validation.
        assert _validate_analysis(raw, ctx) is None

    def test_hallucinated_id_dropped_but_valid_rec_kept(self, ctx):
        raw = {"summary": "s", "committee_questions": [], "recommendations": [
            {"match_id": 999, "action": "cite", "rationale": "ghost"},
            {"match_id": 1, "action": "cite", "rationale": "real"},
        ]}
        out = _validate_analysis(raw, ctx)
        assert out is not None
        assert [r["rationale"] for r in out["recommendations"]] == ["real"]

    def test_boolean_match_id_cannot_impersonate_id_one(self, ctx):
        raw = {"summary": "s", "committee_questions": [], "recommendations": [
            {"match_id": True, "action": "cite", "rationale": "sneaky"},
        ]}
        out = _validate_analysis(raw, ctx)
        assert out is None  # the only rec dropped -> nothing survives

    @pytest.mark.parametrize("q", [
        "just a string",
        {"counter": "no question key"},
        {"question": "", "counter": "empty"},
        {"question": None, "counter": "x"},
        {"question": {"nested": "dict"}, "counter": "x"},
        None, 42,
    ])
    def test_hostile_questions_dropped(self, ctx, q):
        raw = {"summary": "s", "committee_questions": [q],
               "recommendations": [{"match_id": 1, "action": "cite",
                                    "rationale": "keep"}]}
        out = _validate_analysis(raw, ctx)
        assert out is not None
        assert out["committee_questions"] == []
        assert len(out["recommendations"]) == 1

    def test_huge_strings_truncated(self, ctx):
        raw = {"summary": "S" * 50_000,
               "committee_questions": [{"question": "Q" * 9_000,
                                       "counter": "C" * 9_000}],
               "recommendations": [{"match_id": 1, "action": "cite",
                                    "rationale": "R" * 9_000}]}
        out = _validate_analysis(raw, ctx)
        assert len(out["summary"]) <= 1_000
        assert len(out["committee_questions"][0]["question"]) <= 400
        assert len(out["committee_questions"][0]["counter"]) <= 700
        assert len(out["recommendations"][0]["rationale"]) <= 400

    def test_caps_on_counts(self, ctx):
        raw = {
            "summary": "s",
            "committee_questions": [
                {"question": f"Q{i}", "counter": ""} for i in range(50)
            ],
            "recommendations": [
                {"match_id": 1, "action": "cite", "rationale": "r"}
                for _ in range(100)
            ],
        }
        out = _validate_analysis(raw, ctx)
        assert len(out["committee_questions"]) <= 10
        assert len(out["recommendations"]) <= 20

    def test_missing_rationale_gets_default_not_crash(self, ctx):
        raw = {"summary": "s", "committee_questions": [],
               "recommendations": [{"match_id": 2, "action": "paraphrase"}]}
        out = _validate_analysis(raw, ctx)
        assert out["recommendations"][0]["rationale"]


# ---------------------------------------------------------------------------
# 5. generate_defense — LLM success path
# ---------------------------------------------------------------------------

class TestGenerateDefenseLLM:
    def test_happy_path_uses_llm_output(self, llm):
        llm.return_value = llm_ok(VALID_LLM_JSON)
        result = generate_defense(stub_scan(), [match_row(1), match_row(2)])
        assert result["success"] is True
        assert result["engine"] == "llm"
        assert result["degraded"] is False
        assert "llm_error" not in result
        assert result["summary"] == VALID_LLM_JSON["summary"]
        assert result["recommendations"][0]["match_id"] == 1
        assert result["document"].startswith("# Defense Document")
        assert "Likely Committee Challenges" in result["document"]
        llm.assert_called_once()

    def test_prompt_contains_scan_data_and_match_ids(self, llm):
        llm.return_value = llm_ok(VALID_LLM_JSON)
        generate_defense(stub_scan(document_name="thesis_v3.docx"),
                         [match_row(7, source_title="Smith 2021")])
        system, user = llm.call_args.args[:2]
        assert "thesis_v3.docx" in user
        assert "id=7" in user
        assert "Smith 2021" in user
        assert "strict json" in system.lower()
        assert "cite" in system.lower()  # action vocabulary stated

    def test_defense_text_included_in_prompt(self, llm):
        llm.return_value = llm_ok(VALID_LLM_JSON)
        generate_defense(stub_scan(), [match_row(1)],
                         defense_text="My draft argument: the overlap is short.")
        user = llm.call_args.args[1]
        assert "My draft argument" in user

    def test_long_defense_text_bounded_in_prompt(self, llm):
        llm.return_value = llm_ok(VALID_LLM_JSON)
        generate_defense(stub_scan(), [match_row(1)],
                         defense_text="D" * 100_000)
        user = llm.call_args.args[1]
        assert len(user) < 20_000  # prompt must not carry 100K chars

    def test_llm_calls_use_focused_sampling(self, llm):
        llm.return_value = llm_ok(VALID_LLM_JSON)
        generate_defense(stub_scan(), [match_row(1)])
        assert llm.call_args.kwargs["temperature"] <= 0.5
        assert llm.call_args.kwargs["max_tokens"] <= 4096


# ---------------------------------------------------------------------------
# 6. generate_defense — every failure degrades to the template
# ---------------------------------------------------------------------------

class TestGenerateDefenseFallback:
    def _assert_template(self, result, expect_error_fragment=None):
        assert result["success"] is True
        assert result["engine"] == "template"
        assert result["degraded"] is True
        assert result["document"].startswith("# Defense Document")
        assert len(result["committee_questions"]) >= 3
        assert isinstance(result["llm_error"], str)
        if expect_error_fragment:
            assert expect_error_fragment.lower() in result["llm_error"].lower()
        # Template recommendations are always valid
        for rec in result["recommendations"]:
            assert rec["action"] in VALID_ACTIONS

    def test_quota_denied_falls_back(self, llm):
        llm.return_value = {"success": False,
                            "error": "Daily AI request limit reached (100/day).",
                            "quota_exceeded": True}
        result = generate_defense(stub_scan(), [match_row(1)])
        self._assert_template(result, "limit reached")
        assert result["recommendations"][0]["match_id"] == 1
        assert result["recommendations"][0]["action"] == "quote"  # 92% exact

    def test_llm_raises_falls_back(self, llm):
        llm.side_effect = ConnectionError("boom")
        result = generate_defense(stub_scan(), [match_row(1)])
        self._assert_template(result, "boom")

    def test_llm_returns_non_dict_falls_back(self, llm):
        llm.return_value = None
        result = generate_defense(stub_scan(), [match_row(1)])
        self._assert_template(result)

    def test_unparseable_content_falls_back(self, llm):
        llm.return_value = llm_ok("I refuse to answer in JSON today.")
        result = generate_defense(stub_scan(), [match_row(1)])
        self._assert_template(result, "unparseable")

    def test_valid_json_failing_validation_falls_back(self, llm):
        # Structurally fine, but every match_id is invented.
        llm.return_value = llm_ok({
            "summary": "s",
            "committee_questions": [],
            "recommendations": [{"match_id": 42, "action": "cite",
                                 "rationale": "ghost"}],
        })
        result = generate_defense(stub_scan(), [match_row(1)])
        self._assert_template(result, "validation")

    def test_hostile_scan_rows_never_raise(self, llm):
        llm.return_value = llm_ok(VALID_LLM_JSON)
        rows = [None, "junk", 42, match_row(True), match_row(3,
                similarity_score=float("nan"))]
        result = generate_defense(
            stub_scan(overall_score=None, document_name=None), rows
        )
        assert result["success"] is True
        assert result["document"]

    def test_empty_scan_still_produces_document(self, llm):
        llm.return_value = llm_ok(VALID_LLM_JSON)  # recommends id=1...
        result = generate_defense(stub_scan(), [])  # ...which doesn't exist
        # LLM rec dropped (no matches) but questions survive -> still LLM
        assert result["success"] is True
        assert all(r["match_id"] is None or isinstance(r["match_id"], int)
                   for r in result["recommendations"])
        assert result["recommendations"] == []  # nothing to act on

    def test_template_summary_mentions_student_draft(self, llm):
        llm.side_effect = RuntimeError("down")
        result = generate_defense(stub_scan(), [match_row(1)],
                                  defense_text="my argument")
        assert "draft argument was received" in result["summary"]

    def test_template_questions_cover_ai_score_branches(self, llm):
        llm.side_effect = RuntimeError("down")
        high = generate_defense(stub_scan(ai_generated_score=75.0),
                                [match_row(1)])
        low = generate_defense(stub_scan(ai_generated_score=5.0),
                               [match_row(1)])
        high_text = json.dumps(high["committee_questions"])
        low_text = json.dumps(low["committee_questions"])
        assert "AI-generated" in high_text or "AI-generated" in high["document"]
        assert "process evidence" in high_text
        assert "entirely your own" in low_text

    @pytest.mark.parametrize("sim,expected_action", [
        (92.0, "quote"), (60.0, "cite"), (25.0, "cite"),
    ])
    def test_template_recommendation_follows_heuristic(
        self, llm, sim, expected_action
    ):
        llm.side_effect = RuntimeError("down")
        result = generate_defense(stub_scan(),
                                  [match_row(1, similarity_score=sim)])
        assert result["recommendations"][0]["action"] == expected_action


# ---------------------------------------------------------------------------
# 7. render_markdown
# ---------------------------------------------------------------------------

class TestRenderMarkdown:
    def test_full_document_structure(self):
        ctx = collect_scan_context(stub_scan(), [match_row(1)])
        analysis = {
            "summary": "Summary line.",
            "committee_questions": [{"question": "Q1?", "counter": "A1."}],
            "recommendations": [{"match_id": 1, "source_title": "T",
                                 "action": "cite", "rationale": "R"}],
        }
        doc = render_markdown(ctx, analysis)
        for heading in ("# Defense Document", "## 1. Scan Overview",
                        "## 2. Situation Summary",
                        "## 3. Likely Committee Challenges",
                        "## 4. Recommended Actions",
                        "## 5. How to Use This Document"):
            assert heading in doc
        assert "| Overall similarity | 42.0% |" in doc
        assert "**cite**" in doc

    def test_table_pipes_escaped(self):
        ctx = collect_scan_context(
            stub_scan(), [match_row(1, source_title="A | B | C")]
        )
        analysis = {"summary": "s", "committee_questions": [],
                    "recommendations": [{"match_id": 1,
                                         "source_title": "A | B | C",
                                         "action": "cite",
                                         "rationale": "x | y"}]}
        doc = render_markdown(ctx, analysis)
        assert "A \\| B \\| C" in doc
        # No raw pipe breakage in the row (exactly the escaped sequence)
        assert "x \\| y" in doc


# ---------------------------------------------------------------------------
# 8. Endpoint contract (DB)
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestDefenseEndpoint:
    URL = "/api/plagiarism/defense/{id}/"

    @staticmethod
    def make_scan(user, **overrides):
        from plagiarism.models import PlagiarismScan
        defaults = dict(document_name="essay.docx",
                        original_text="word " * 100,
                        overall_score=42.0, ai_generated_score=18.0,
                        word_count=500, sentence_count=24,
                        status="completed")
        defaults.update(overrides)
        return PlagiarismScan.objects.create(user=user, **defaults)

    @staticmethod
    def make_match(scan, **overrides):
        from plagiarism.models import PlagiarismMatch
        defaults = dict(matched_text="verbatim overlap text here",
                        source_url="https://example.org/p",
                        source_title="Source Title",
                        similarity_score=92.0, match_type="exact",
                        position_start=0, position_end=40)
        defaults.update(overrides)
        return PlagiarismMatch.objects.create(scan=scan, **defaults)

    @staticmethod
    def llm_payload_for(*match_ids):
        """LLM response referencing the REAL auto-generated match ids.

        DB sequences are not reset between tests, so a hardcoded id=1
        would silently drop every recommendation in later tests.
        """
        return llm_ok({
            "summary": "One verbatim paragraph drives the score.",
            "committee_questions": [
                {"question": "Paragraph 3 matches a published survey?",
                 "counter": "Add an in-text citation with page number."},
            ],
            "recommendations": [
                {"match_id": mid, "action": "quote",
                 "rationale": "92% verbatim overlap requires quotation."}
                for mid in match_ids
            ],
        })

    def test_owner_gets_document(self, auth_client, user, llm):
        scan = self.make_scan(user)
        match = self.make_match(scan)
        llm.return_value = self.llm_payload_for(match.id)
        resp = auth_client.post(self.URL.format(id=scan.id), {}, format="json")
        assert resp.status_code == 200, resp.data
        assert resp.data["success"] is True
        assert resp.data["engine"] == "llm"
        assert resp.data["document"].startswith("# Defense Document")
        assert resp.data["recommendations"][0]["match_id"] == match.id

    def test_other_users_scan_is_404_not_403(self, second_user, llm):
        from rest_framework.test import APIClient
        client = APIClient()
        client.force_authenticate(user=second_user)
        owner = second_user.__class__.objects.create_user(
            email="owner@test.com", username="owner",
            password="x" * 10, email_verified=True,
        )
        scan = self.make_scan(owner)
        resp = client.post(self.URL.format(id=scan.id), {}, format="json")
        # Ownership leak check: must equal the missing-scan response.
        missing = client.post(self.URL.format(id=999_999), {}, format="json")
        assert resp.status_code == 404
        assert missing.status_code == 404
        assert resp.data == missing.data
        llm.assert_not_called()

    def test_unauthenticated_rejected(self, api_client):
        resp = api_client.post(self.URL.format(id=1), {}, format="json")
        assert resp.status_code in (401, 403)

    def test_unverified_email_rejected(self, api_client, db):
        from django.contrib.auth import get_user_model
        unverified = get_user_model().objects.create_user(
            email="u@test.com", username="u", password="x" * 10,
            email_verified=False,
        )
        api_client.force_authenticate(user=unverified)
        resp = api_client.post(self.URL.format(id=1), {}, format="json")
        assert resp.status_code == 403
        assert "verify your email" in str(resp.data).lower()

    @pytest.mark.parametrize("bad_status",
                             ["pending", "processing", "failed"])
    def test_incomplete_scan_400(self, auth_client, user, bad_status, llm):
        scan = self.make_scan(user, status=bad_status)
        resp = auth_client.post(self.URL.format(id=scan.id), {}, format="json")
        assert resp.status_code == 400
        assert "no results" in resp.data["error"].lower()
        llm.assert_not_called()

    @pytest.mark.parametrize("ok_status", ["completed", "degraded"])
    def test_finished_scans_accepted(self, auth_client, user, ok_status, llm):
        scan = self.make_scan(user, status=ok_status)
        match = self.make_match(scan)
        llm.return_value = self.llm_payload_for(match.id)
        resp = auth_client.post(self.URL.format(id=scan.id), {}, format="json")
        assert resp.status_code == 200, resp.data

    @pytest.mark.parametrize("defense_text", [
        123, ["a"], {"x": 1}, True, 3.14,
    ])
    def test_non_string_defense_text_400(self, auth_client, user,
                                         defense_text, llm):
        scan = self.make_scan(user)
        resp = auth_client.post(self.URL.format(id=scan.id),
                                {"defense_text": defense_text}, format="json")
        assert resp.status_code == 400
        assert "string" in resp.data["error"].lower()
        llm.assert_not_called()

    def test_json_array_body_400_not_500(self, auth_client, user, llm):
        scan = self.make_scan(user)
        resp = auth_client.post(self.URL.format(id=scan.id),
                                [1, 2, 3], format="json")
        assert resp.status_code == 400
        llm.assert_not_called()

    def test_oversized_defense_text_400(self, auth_client, user, llm):
        scan = self.make_scan(user)
        resp = auth_client.post(
            self.URL.format(id=scan.id),
            {"defense_text": "x" * (MAX_DEFENSE_CHARS + 1)},
            format="json",
        )
        assert resp.status_code == 400
        assert f"{MAX_DEFENSE_CHARS:,}" in resp.data["error"]
        llm.assert_not_called()

    def test_null_defense_text_treated_as_empty(self, auth_client, user, llm):
        scan = self.make_scan(user)
        match = self.make_match(scan)
        llm.return_value = self.llm_payload_for(match.id)
        resp = auth_client.post(self.URL.format(id=scan.id),
                                {"defense_text": None}, format="json")
        assert resp.status_code == 200, resp.data

    def test_quota_fallback_returns_200_with_document(
        self, auth_client, user, llm
    ):
        # Design lock: this feature NEVER 429s — quota denial degrades to
        # the deterministic template with a usable document.
        llm.return_value = {"success": False,
                            "error": "Daily AI request limit reached (100/day).",
                            "quota_exceeded": True}
        scan = self.make_scan(user)
        self.make_match(scan)
        resp = auth_client.post(self.URL.format(id=scan.id), {}, format="json")
        assert resp.status_code == 200
        assert resp.data["engine"] == "template"
        assert resp.data["degraded"] is True
        assert resp.data["document"]
        assert "limit reached" in resp.data["llm_error"].lower()

    def test_llm_failure_still_yields_valid_actions(
        self, auth_client, user, llm
    ):
        llm.side_effect = RuntimeError("network down")
        scan = self.make_scan(user)
        self.make_match(scan, similarity_score=95.0, match_type="exact")
        self.make_match(scan, similarity_score=30.0, match_type="paraphrased")
        resp = auth_client.post(self.URL.format(id=scan.id), {}, format="json")
        assert resp.status_code == 200
        actions = [r["action"] for r in resp.data["recommendations"]]
        assert actions == ["quote", "cite"]
        for a in actions:
            assert a in VALID_ACTIONS

    def test_scan_without_matches_still_works(self, auth_client, user, llm):
        llm.side_effect = RuntimeError("down")
        scan = self.make_scan(user, overall_score=0.0, ai_generated_score=0.0)
        resp = auth_client.post(self.URL.format(id=scan.id), {}, format="json")
        assert resp.status_code == 200
        assert resp.data["recommendations"] == []
        assert len(resp.data["committee_questions"]) >= 3
        assert "0" in resp.data["document"]

    def test_nonexistent_scan_404(self, auth_client, llm):
        resp = auth_client.post(self.URL.format(id=42_424), {}, format="json")
        assert resp.status_code == 404
        llm.assert_not_called()

    def test_hostile_match_rows_from_db_never_break_endpoint(
        self, auth_client, user, llm
    ):
        scan = self.make_scan(user)
        # Extreme values allowed by the schema (choices aren't DB-enforced)
        m1 = self.make_match(scan, similarity_score=-100.0, match_type="bogus",
                             source_title="", matched_text="x")
        m2 = self.make_match(scan, similarity_score=99999.0, match_type="exact",
                             source_url="not-a-url")
        llm.return_value = self.llm_payload_for(m1.id, m2.id)
        resp = auth_client.post(self.URL.format(id=scan.id), {}, format="json")
        assert resp.status_code == 200
        # Both LLM recs reference REAL ids -> they survive sanitisation.
        assert {r["match_id"] for r in resp.data["recommendations"]} \
            == {m1.id, m2.id}
        for rec in resp.data["recommendations"]:
            assert rec["action"] in VALID_ACTIONS
            assert isinstance(rec["match_id"], int)  # never a bool/str
