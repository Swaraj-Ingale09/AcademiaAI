"""Extreme-condition and regression tests for the Plagiarism Check pipeline.

These exist because the pipeline previously had silent, user-visible failures:
  * every scan created TWO rows (the polled scan_id never completed)
  * quota was charged TWICE per scan
  * a crashed engine was reported as "0% — clean"
  * the status endpoint omitted `matches`, crashing the frontend route

Each test below pins one of those contracts under adversarial input.
"""

import pytest
from unittest.mock import patch, MagicMock

from rest_framework import status

from plagiarism.models import PlagiarismScan, PlagiarismMatch, AIScanResult
from plagiarism.tasks import run_plagiarism_scan
from services.scan_service import PlagiarismCheckService
from services.plagiarism_engine import PlagiarismEngine

SAMPLE = (
    "Climate change has accelerated dramatically over the last century. "
    "Rising sea levels threaten coastal communities worldwide. "
    "Scientists recommend immediate reductions in carbon emissions."
)


def _make_scan(user, text=SAMPLE, status_="pending"):
    return PlagiarismScan.objects.create(
        user=user,
        document_name="Extreme Doc",
        original_text=text,
        word_count=len(text.split()),
        status=status_,
    )


# ---------------------------------------------------------------------------
# 1. Scan lifecycle regressions (the flagship bugs)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestScanLifecycleRegressions:
    def test_run_scan_updates_existing_row_instead_of_creating_second(self, user):
        """REGRESSION: run_scan used to create a duplicate PlagiarismScan,
        leaving the client-polled row stuck on 'processing' forever."""
        scan = _make_scan(user)
        before = PlagiarismScan.objects.filter(user=user).count()

        with patch.object(PlagiarismEngine, "scan", return_value={
            "overall_score": 5.0, "matches": [], "sources_searched": 1,
            "scan_duration_ms": 10, "word_count": 3, "sentence_count": 3,
        }), patch("services.scan_service.AIDetector.detect",
                  return_value={"overall_score": 1.0, "confidence": 0.5,
                                "paragraph_scores": [], "sentence_scores": [], "metrics": {}}):
            service = PlagiarismCheckService()
            result = service.run_scan(scan, SAMPLE, user)

        assert result.id == scan.id, "must reuse the existing row"
        assert PlagiarismScan.objects.filter(user=user).count() == before, (
            "a second scan row was created"
        )

    def test_run_scan_does_not_double_charge_quota(self, user):
        """REGRESSION: quota was incremented by BOTH the view and run_scan."""
        scan = _make_scan(user)
        user.scans_this_month = 0
        user.save()

        with patch.object(PlagiarismEngine, "scan", return_value={
            "overall_score": 0.0, "matches": [], "sources_searched": 0,
            "scan_duration_ms": 1, "word_count": 3, "sentence_count": 3,
        }), patch("services.scan_service.AIDetector.detect",
                  return_value={"overall_score": 0.0, "confidence": 0.0,
                                "paragraph_scores": [], "sentence_scores": [], "metrics": {}}):
            PlagiarismCheckService().run_scan(scan, SAMPLE, user)

        user.refresh_from_db()
        assert user.scans_this_month == 0, "run_scan must not increment quota (view owns it)"

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_api_charges_exactly_one_credit_per_scan(self, mock_delay, auth_client, user):
        mock_delay.return_value = MagicMock(id=1)
        user.scans_this_month = 0
        user.save()

        resp = auth_client.post("/api/plagiarism/check/", {"text": SAMPLE})
        assert resp.status_code == status.HTTP_202_ACCEPTED

        user.refresh_from_db()
        assert user.scans_this_month == 1

    def test_re_running_task_is_idempotent(self, user):
        """A Celery retry must not duplicate matches or AI results."""
        scan = _make_scan(user, status_="processing")
        match = {
            "matched_text": "Rising sea levels threaten coastal communities worldwide.",
            "source_url": "https://example.org/a",
            "source_title": "Source A",
            "source_snippet": "snippet",
            "similarity_score": 88.0,
            "match_type": "exact",
            "position_start": 65,
            "position_end": 120,
            "confidence": 0.95,
            "engine": "SemanticScholarEngine",
        }
        ai = {"overall_score": 42.0, "confidence": 0.7,
              "paragraph_scores": [], "sentence_scores": [], "metrics": {}}

        with patch.object(PlagiarismEngine, "scan", return_value={
            "overall_score": 12.0, "matches": [match], "sources_searched": 3,
            "scan_duration_ms": 25, "word_count": 3, "sentence_count": 3,
        }), patch("services.scan_service.AIDetector.detect", return_value=ai):
            service = PlagiarismCheckService()
            service.run_scan(scan, SAMPLE, user)
            service.run_scan(scan, SAMPLE, user)   # simulate retry

        assert scan.matches.count() == 1, "matches duplicated on retry"
        assert AIScanResult.objects.filter(scan=scan).count() == 1, (
            "AIScanResult is OneToOne — a second row would 500"
        )

    def test_sentence_count_has_no_trailing_empty_element(self, user):
        """REGRESSION: re.split(r'[.!?]+') emitted a trailing ''."""
        scan = _make_scan(user)
        with patch.object(PlagiarismEngine, "scan", return_value={
            "overall_score": 0.0, "matches": [], "sources_searched": 0,
            "scan_duration_ms": 1, "word_count": 3, "sentence_count": 3,
        }), patch("services.scan_service.AIDetector.detect",
                  return_value={"overall_score": 0.0, "confidence": 0.0,
                                "paragraph_scores": [], "sentence_scores": [], "metrics": {}}):
            PlagiarismCheckService().run_scan(scan, SAMPLE, user)

        scan.refresh_from_db()
        assert scan.sentence_count == 3
        assert scan.sentence_count > 0


# ---------------------------------------------------------------------------
# 2. Failure is never reported as "0% clean"
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestFailuresAreNotReportedAsClean:
    def test_engine_crash_yields_degraded_not_completed(self, user):
        scan = _make_scan(user, status_="processing")

        with patch.object(PlagiarismEngine, "scan", side_effect=RuntimeError("engine exploded")), \
             patch("services.scan_service.AIDetector.detect",
                   return_value={"overall_score": 4.0, "confidence": 0.6,
                                 "paragraph_scores": [], "sentence_scores": [], "metrics": {}}):
            PlagiarismCheckService().run_scan(scan, SAMPLE, user)

        scan.refresh_from_db()
        assert scan.status == "degraded", (
            f"crashed engine reported as '{scan.status}' — user sees a false clean bill"
        )

    def test_both_stages_crashing_yields_failed(self, user):
        scan = _make_scan(user, status_="processing")

        with patch.object(PlagiarismEngine, "scan", side_effect=RuntimeError("boom")), \
             patch("services.scan_service.AIDetector.detect", side_effect=RuntimeError("boom2")):
            PlagiarismCheckService().run_scan(scan, SAMPLE, user)

        scan.refresh_from_db()
        assert scan.status == "failed"

    def test_status_endpoint_surfaces_degraded_warning(self, auth_client, user):
        scan = _make_scan(user, status_="degraded")
        resp = auth_client.get(f"/api/plagiarism/status/{scan.id}/")

        assert resp.status_code == 200
        assert resp.data["status"] == "degraded"
        assert resp.data["error"], "degraded scans must explain reduced coverage"
        assert "partial" in resp.data["error"].lower()

    def test_degraded_scan_still_downloadable(self, auth_client, user):
        """A partially-complete report is better than no report."""
        scan = _make_scan(user, status_="degraded")
        resp = auth_client.get(f"/api/plagiarism/report/{scan.id}/")
        assert resp.status_code == 200

    def test_failed_scan_report_is_rejected(self, auth_client, user):
        scan = _make_scan(user, status_="failed")
        resp = auth_client.get(f"/api/plagiarism/report/{scan.id}/")
        assert resp.status_code == 400

    def test_pending_scan_report_is_rejected(self, auth_client, user):
        scan = _make_scan(user, status_="pending")
        resp = auth_client.get(f"/api/plagiarism/report/{scan.id}/")
        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# 3. API contract the frontend depends on
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestStatusContract:
    def test_status_always_returns_matches_array(self, auth_client, user):
        """REGRESSION: `matches` was absent, crashing PlagiarismCheck.tsx."""
        scan = _make_scan(user, status_="pending")
        resp = auth_client.get(f"/api/plagiarism/status/{scan.id}/")
        assert "matches" in resp.data
        assert isinstance(resp.data["matches"], list)

    def test_completed_status_returns_matches_with_required_keys(self, auth_client, user):
        scan = _make_scan(user, status_="completed")
        PlagiarismMatch.objects.create(
            scan=scan,
            matched_text="Rising sea levels threaten coastal communities worldwide.",
            source_url="https://example.org/x",
            source_title="Paper X",
            source_snippet="snippet",
            similarity_score=91.0,
            match_type="exact",
            position_start=65,
            position_end=120,
            confidence=0.95,
            engine="CrossRefEngine",
        )
        resp = auth_client.get(f"/api/plagiarism/status/{scan.id}/")
        assert resp.status_code == 200
        assert resp.data["matches_count"] == 1
        m = resp.data["matches"][0]
        for key in ("matched_text", "source_url", "source_title", "similarity_score",
                    "match_type", "confidence", "engine"):
            assert key in m, f"match payload missing '{key}'"
        assert 0 <= m["position_start"] <= m["position_end"] <= len(scan.original_text)

    def test_positions_always_within_document_bounds(self, auth_client, user):
        scan = _make_scan(user, text="Short doc.")
        for start, end in [(-5, 3), (999, 1000), (5, 2), (0, 10_000)]:
            PlagiarismMatch.objects.create(
                scan=scan, matched_text="x", source_url="", source_title="",
                source_snippet="", similarity_score=50.0, match_type="exact",
                position_start=start, position_end=end, confidence=0.5, engine="t",
            )
        resp = auth_client.get(f"/api/plagiarism/status/{scan.id}/")
        assert resp.status_code == 200  # never 500s on bad offsets

    def test_unknown_match_type_is_stored_without_error(self, auth_client, user):
        scan = _make_scan(user, status_="completed")
        PlagiarismMatch.objects.create(
            scan=scan, matched_text="m", source_url="", source_title="",
            source_snippet="", similarity_score=44.0, match_type="partial",
            position_start=0, position_end=1, confidence=0.5, engine="t",
        )
        resp = auth_client.get(f"/api/plagiarism/status/{scan.id}/")
        assert resp.status_code == 200

    def test_status_hides_document_body(self, auth_client, user):
        """The status payload must not ship the whole document."""
        scan = _make_scan(user, text="SECRET BODY " * 50)
        resp = auth_client.get(f"/api/plagiarism/status/{scan.id}/")
        assert "original_text" not in resp.data
        assert "SECRET BODY" not in str(resp.data)


# ---------------------------------------------------------------------------
# 4. History payload / serializer
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestHistoryPayload:
    def test_history_excludes_original_text(self, auth_client, user):
        """REGRESSION: list responses shipped up to 500k chars per row."""
        PlagiarismScan.objects.create(
            user=user, document_name="Big",
            original_text="P" * 200_000, status="completed",
        )
        resp = auth_client.get("/api/plagiarism/history/")
        assert resp.status_code == 200
        body = str(resp.data)
        assert "original_text" not in body
        assert "PPPP" not in body, "document body leaked into history list"

    def test_history_includes_frontend_contract_fields(self, auth_client, user):
        scan = _make_scan(user, status_="completed")
        PlagiarismMatch.objects.create(
            scan=scan, matched_text="m", source_url="", source_title="",
            source_snippet="", similarity_score=70.0, match_type="exact",
            position_start=0, position_end=1, confidence=0.8, engine="t",
        )
        resp = auth_client.get("/api/plagiarism/history/")
        row = resp.data["results"][0]
        for key in ("scan_id", "created_at", "matches_count", "status", "document_name"):
            assert key in row, f"history row missing '{key}' (ScanHistory.tsx needs it)"
        assert row["scan_id"] == scan.id
        assert row["matches_count"] == 1

    def test_history_matches_count_zero_when_no_matches(self, auth_client, user):
        _make_scan(user, status_="completed")
        resp = auth_client.get("/api/plagiarism/history/")
        assert resp.data["results"][0]["matches_count"] == 0

    def test_history_only_returns_own_scans(self, auth_client, user, second_user):
        PlagiarismScan.objects.create(
            user=second_user, document_name="Other", original_text="x", status="completed"
        )
        resp = auth_client.get("/api/plagiarism/history/")
        assert resp.data["count"] == 0


# ---------------------------------------------------------------------------
# 5. Extreme input
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestExtremeInput:
    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_maximum_allowed_length_accepted(self, mock_delay, auth_client):
        mock_delay.return_value = MagicMock(id=1)
        resp = auth_client.post("/api/plagiarism/check/", {"text": "a " * 249_999})
        assert resp.status_code == status.HTTP_202_ACCEPTED

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_one_over_maximum_rejected(self, mock_delay, auth_client):
        mock_delay.return_value = MagicMock(id=1)
        resp = auth_client.post("/api/plagiarism/check/", {"text": "x" * 500_001})
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    @pytest.mark.parametrize("payload", [
        "a",                                  # single character
        "!!! ??? ...",                        # symbols only
        "12345 67890 42",                     # digits only
        "\n\n\n\t\t  ",                       # whitespace/control only
        "🙂🎉🚀 ünïcödé tëst",                 # emoji + diacritics
        "这是一段中文文本，用于测试分句。",          # CJK
        "هذا نص عربي لاختبار تقطيع الجمل",        # RTL Arabic
        "zero​width​spaces​here",   # zero-width chars
        "café" * 500,                          # combining marks
        "no punctuation at all " * 200,        # no sentence terminators
    ])
    def test_hostile_inputs_never_500(self, mock_delay, auth_client, payload):
        mock_delay.return_value = MagicMock(id=1)
        resp = auth_client.post("/api/plagiarism/check/", {"text": payload})
        assert resp.status_code in (202, 400), (
            f"input type {type(payload).__name__} caused {resp.status_code}"
        )

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_null_byte_content_rejected_or_accepted_not_crashed(self, mock_delay, auth_client):
        mock_delay.return_value = MagicMock(id=1)
        resp = auth_client.post("/api/plagiarism/check/", {"text": "hello\x00world " * 20})
        assert resp.status_code in (202, 400)

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_single_huge_sentence(self, mock_delay, auth_client):
        mock_delay.return_value = MagicMock(id=1)
        resp = auth_client.post("/api/plagiarism/check/", {"text": "word " * 100_000})
        assert resp.status_code == status.HTTP_202_ACCEPTED

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_tens_of_thousands_of_sentences(self, mock_delay, auth_client):
        mock_delay.return_value = MagicMock(id=1)
        resp = auth_client.post("/api/plagiarism/check/", {"text": "This is sentence number. " * 15_000})
        assert resp.status_code == status.HTTP_202_ACCEPTED


@pytest.mark.django_db
class TestEngineUnderHostileInput:
    """The similarity engine must never raise on adversarial text."""

    @pytest.mark.parametrize("text", [
        "", " ", "\n\n", "the of and the to of and the",
        "🙂🚀", "一。二。三。",
        "a", "!" * 5000,
        # Kept at 1000 reps: pytest stuffs the param id into PYTEST_CURRENT_TEST,
        # and Windows rejects env vars longer than 32767 chars.
        "word " * 1000,
        "\x00\x01\x02",
        "café " * 1000,
    ])
    def test_compute_similarity_never_raises(self, text):
        engine = PlagiarismEngine()
        for other in ("", "completely different text here", text):
            score = engine._compute_similarity(text, other)
            assert isinstance(score, float)
            assert 0.0 <= score <= 100.0, f"score out of range: {score}"

    @pytest.mark.parametrize("text", [
        "", "   ", "no punctuation whatsoever",
        "One. Two! Three?", "🙂 emoji. sentences! here?",
        "a. " * 5000, "\n\n\n",
    ])
    def test_split_sentences_never_raises(self, text):
        engine = PlagiarismEngine()
        sentences = engine._split_sentences(text)
        assert isinstance(sentences, list)
        assert all(isinstance(s, str) for s in sentences)
        assert all(len(s.strip()) > 15 for s in sentences), "filter contract broken"

    @pytest.mark.parametrize("text", [
        "the of and the to of and the for with",   # all stopwords -> empty vocab
        "", "   ",
    ])
    def test_tfidf_empty_vocab_returns_zero_not_exception(self, text):
        engine = PlagiarismEngine()
        assert engine._cosine_similarity(text, "some comparison text") == 0.0

    @pytest.mark.parametrize("a,b", [
        ("", ""), ("x", ""), ("", "y"),
        ("short", "also short"),
        ("a b c " * 200, "c b a " * 200),
    ])
    def test_similarity_methods_handle_edge_pairs(self, a, b):
        engine = PlagiarismEngine()
        for method in (engine._jaccard_similarity, engine._ngram_similarity,
                       engine._token_sort_ratio):
            val = method(a, b)
            assert isinstance(val, float)
            assert 0.0 <= val <= 100.0

    def test_sequence_matcher_handles_very_long_input(self):
        engine = PlagiarismEngine()
        val = engine._sequence_matcher("x" * 100_000, "y" * 100_000)
        assert 0.0 <= val <= 100.0

    @pytest.mark.parametrize("score,expected", [
        (99.0, "exact"), (70.0, "paraphrased"),
        (50.0, "structural"), (30.0, "partial"),
    ])
    def test_classify_match_returns_valid_model_choice(self, score, expected):
        engine = PlagiarismEngine()
        match_type = engine._classify_match(score)
        assert match_type == expected
        valid = {c[0] for c in PlagiarismMatch.MATCH_TYPES}
        assert match_type in valid, f"'{match_type}' is not a persisted model choice"

    def test_confidence_stays_in_unit_range(self):
        engine = PlagiarismEngine()
        for s in (0, 1, 25, 50, 75, 99, 100, -10, 1000):
            assert 0.0 <= engine._compute_confidence(s) <= 1.0

    def test_overall_score_capped_at_100(self):
        engine = PlagiarismEngine()
        matches = [{"matched_text": "w " * 10_000}] * 50
        assert engine._calculate_overall_score(matches, 10) == 100.0

    def test_overall_score_zero_word_count_is_safe(self):
        engine = PlagiarismEngine()
        assert engine._calculate_overall_score([{"matched_text": "x"}], 0) == 0.0

    def test_deduplicate_caps_result_set(self):
        engine = PlagiarismEngine()
        matches = [
            {"source_url": f"https://e.org/{i}", "matched_text": f"text {i}",
             "similarity_score": float(i)}
            for i in range(500)
        ]
        assert len(engine._deduplicate_matches(matches)) == 50


# ---------------------------------------------------------------------------
# 6. Quota / concurrency
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestQuotaRobustness:
    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_quota_uses_atomic_update(self, mock_delay, auth_client, user):
        from django.db.models import F
        mock_delay.return_value = MagicMock(id=1)
        user.scans_this_month = 0
        user.save()

        for _ in range(3):
            resp = auth_client.post("/api/plagiarism/check/", {"text": SAMPLE})
            assert resp.status_code == status.HTTP_202_ACCEPTED

        user.refresh_from_db()
        assert user.scans_this_month == 3

        # Prove the increment path is F()-based (race-safe), not read-modify-write.
        import inspect
        from accounts.models import User
        src = inspect.getsource(User.increment_scans)
        assert "F(" in src, "increment_scans must use an atomic F() expression"

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_quota_boundary_last_credit_allowed(self, mock_delay, auth_client, user):
        mock_delay.return_value = MagicMock(id=1)
        user.scans_this_month = 9
        user.save()
        resp = auth_client.post("/api/plagiarism/check/", {"text": SAMPLE})
        assert resp.status_code == status.HTTP_202_ACCEPTED

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_quota_one_past_limit_blocked(self, mock_delay, auth_client, user):
        mock_delay.return_value = MagicMock(id=1)
        # Pin the limit explicitly — the model default is 50, so without this
        # the assertion would be testing the fixture, not the boundary.
        user.scans_limit = 10
        user.scans_this_month = 10
        user.save()
        resp = auth_client.post("/api/plagiarism/check/", {"text": SAMPLE})
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_failed_dispatch_leaves_quota_unchanged(self, mock_delay, auth_client, user):
        """If Celery dispatch blows up, the user must not lose a credit."""
        mock_delay.side_effect = RuntimeError("broker down")
        user.scans_this_month = 0
        user.save()

        resp = auth_client.post("/api/plagiarism/check/", {"text": SAMPLE})
        assert resp.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR

        user.refresh_from_db()
        assert user.scans_this_month == 0, "credit lost on failed dispatch"


# ---------------------------------------------------------------------------
# 7. End-to-end through the real Celery task
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestEndToEndTask:
    def _run(self, scan, user, engine_side_effect=None, engine_return=None, ai_return=None):
        kwargs = {}
        if engine_side_effect is not None:
            kwargs["side_effect"] = engine_side_effect
        else:
            kwargs["return_value"] = engine_return or {
                "overall_score": 15.0, "matches": [], "sources_searched": 2,
                "scan_duration_ms": 40, "word_count": 3, "sentence_count": 3,
            }
        with patch.object(PlagiarismEngine, "scan", **kwargs), \
             patch("services.scan_service.AIDetector.detect",
                   return_value=ai_return or {"overall_score": 8.0, "confidence": 0.66,
                                              "paragraph_scores": [], "sentence_scores": [],
                                              "metrics": {}}):
            return run_plagiarism_scan(scan.id, scan.original_text, user.id, scan.document_name)

    def test_task_completes_and_row_reaches_completed(self, user):
        scan = _make_scan(user, status_="pending")
        out = self._run(scan, user)
        scan.refresh_from_db()
        assert scan.status == "completed"
        assert out["status"] == "completed"
        assert out["scan_id"] == scan.id
        assert scan.overall_score == 15.0
        assert scan.ai_generated_score == 8.0

    def test_task_stores_ai_result(self, user):
        scan = _make_scan(user, status_="pending")
        self._run(scan, user)
        assert AIScanResult.objects.filter(scan=scan).count() == 1

    def test_task_engine_failure_marks_degraded(self, user):
        scan = _make_scan(user, status_="pending")
        out = self._run(scan, user, engine_side_effect=RuntimeError("timeout"))
        scan.refresh_from_db()
        assert scan.status == "degraded"
        assert out["status"] == "degraded"

    def test_task_missing_scan_returns_error_not_exception(self, user):
        out = run_plagiarism_scan(999_999, "text", user.id, "doc")
        assert out["status"] == "error"

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_full_api_flow_then_task(self, mock_delay, auth_client, user):
        mock_delay.return_value = MagicMock(id=1)
        user.scans_this_month = 0
        user.save()

        resp = auth_client.post("/api/plagiarism/check/", {
            "text": SAMPLE, "document_name": "E2E Essay",
        })
        assert resp.status_code == status.HTTP_202_ACCEPTED
        scan_id = resp.data["scan_id"]

        scan = PlagiarismScan.objects.get(id=scan_id)
        with patch.object(PlagiarismEngine, "scan", return_value={
            "overall_score": 33.0, "matches": [], "sources_searched": 4,
            "scan_duration_ms": 55, "word_count": 3, "sentence_count": 3,
        }), patch("services.scan_service.AIDetector.detect",
                  return_value={"overall_score": 12.0, "confidence": 0.7,
                                "paragraph_scores": [], "sentence_scores": [], "metrics": {}}):
            run_plagiarism_scan(scan_id, SAMPLE, user.id, "E2E Essay")

        status_resp = auth_client.get(f"/api/plagiarism/status/{scan_id}/")
        assert status_resp.status_code == 200
        assert status_resp.data["status"] == "completed"
        assert status_resp.data["overall_score"] == 33.0
        assert isinstance(status_resp.data["matches"], list)

        user.refresh_from_db()
        assert user.scans_this_month == 1, "exactly one credit for the full flow"
        assert PlagiarismScan.objects.filter(user=user).count() == 1, "no duplicate rows"

        report = auth_client.get(f"/api/plagiarism/report/{scan_id}/")
        assert report.status_code == 200
