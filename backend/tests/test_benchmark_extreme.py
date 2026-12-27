"""Extreme-condition tests for Cross-Institutional Anonymous
Benchmarking (ultimate-feature-enhancement-plan #3).

Contracts locked here:
  1. Privacy math is exact under zero noise (ZeroRNG -> u=0.5 -> 0.0):
     percentile = histogram-interpolated rank, median = midpoint of the
     noisy-cumulative 50% bin, both strictly bounded 0-100, monotonic
     in the input score.
  2. k-anonymity: fewer than MIN_PEERS (5) usable peer scores ->
     ``available: False`` with a reason — never a fingerprintable
     percentile. Junk peers (None/bool/NaN/non-numeric) are filtered.
  3. Differential privacy: every reported number derives from the
     Laplace-noised histogram; ``dp_epsilon`` (env ``DP_EPSILON``,
     clamped 0.01-100, default 1.0), ``k_anonymity`` and ``noised``
     are disclosed in every response.
  4. Cross-institutional scope: the requesting user's own scans AND
     their institution's scans never enter the peer pool; only other
     institutions' completed scans do.
  5. Endpoint: authenticated + email-verified; JSON-object body;
     EXACTLY one of scan_id/score (0 otherwise); owned+completed scan
     (foreign 404 identical to missing, incomplete 400); score must be
     a real 0-100 number (bool/junk/NaN/out-of-range 400); privacy
     floor yields 200 + available:False (never an error status); no
     LLM, no network.
"""

import json
import math
import random

import pytest
from unittest.mock import patch

from services.benchmark import (
    MAX_PEERS,
    MIN_PEERS,
    _ordinal,
    benchmark_peers,
    benchmark_scan,
    benchmark_score,
    benchmark_scores,
    dp_noise,
    resolve_epsilon,
    risk_level,
)

URL = "/api/plagiarism/benchmark/"

PEERS_5 = [10.0, 20.0, 30.0, 40.0, 50.0]


class ZeroRNG:
    """u = 0.5 -> noise exactly 0.0 (deterministic arithmetic)."""

    def random(self):
        return 0.5


ZERO = ZeroRNG()


def bench(score, peers=PEERS_5, **kwargs):
    kwargs.setdefault("rng", ZERO)
    return benchmark_scores(score, peers, **kwargs)


def make_scan(db_user, sim, ai, status="completed"):
    from plagiarism.models import PlagiarismScan
    return PlagiarismScan.objects.create(
        user=db_user,
        document_name="essay.docx",
        original_text="body text for the scan record here",
        overall_score=sim,
        ai_generated_score=ai,
        status=status,
    )


# ---------------------------------------------------------------------------
# 1. Epsilon + noise primitives
# ---------------------------------------------------------------------------

class TestEpsilon:
    def test_default_one(self, monkeypatch):
        monkeypatch.delenv("DP_EPSILON", raising=False)
        assert resolve_epsilon(None) == 1.0

    @pytest.mark.parametrize("raw,expected", [
        ("0.5", 0.5), ("2.5", 2.5), ("0.01", 0.01), ("100", 100.0),
    ])
    def test_env_valid(self, monkeypatch, raw, expected):
        monkeypatch.setenv("DP_EPSILON", raw)
        assert resolve_epsilon(None) == expected

    @pytest.mark.parametrize("raw", ["junk", "-1", "0", "1000", "nan"])
    def test_env_invalid_falls_back(self, monkeypatch, raw):
        monkeypatch.setenv("DP_EPSILON", raw)
        assert resolve_epsilon(None) == 1.0

    @pytest.mark.parametrize("value,expected", [
        (2.5, 2.5), (0, 0.01), (5000, 100.0), ("0.25", 0.25),
    ])
    def test_explicit_value_clamped(self, value, expected):
        assert resolve_epsilon(value) == expected

    @pytest.mark.parametrize("value", [
        True, False, "abc", None, float("nan"), float("inf"), [],
    ])
    def test_junk_falls_back(self, value):
        assert resolve_epsilon(value) == 1.0


class TestDpNoise:
    def test_zero_scale_is_zero(self):
        assert dp_noise(0.0, ZERO) == 0.0
        assert dp_noise(-5.0, ZERO) == 0.0

    def test_zero_rng_is_zero_noise(self):
        assert dp_noise(1.0, ZERO) == 0.0

    def test_seeded_rng_reproducible(self):
        first = dp_noise(1.0, random.Random(42))
        second = dp_noise(1.0, random.Random(42))
        assert first == second

    def test_noise_bounded_by_scale(self):
        rng = random.Random(42)
        samples = [dp_noise(1.0, rng) for _ in range(500)]
        assert all(abs(s) < 12.0 for s in samples)

    def test_noise_has_both_signs(self):
        rng = random.Random(7)
        samples = [dp_noise(1.0, rng) for _ in range(200)]
        assert any(s > 0 for s in samples)
        assert any(s < 0 for s in samples)

    def test_smaller_epsilon_means_larger_noise(self):
        # epsilon 0.01 -> scale 100; epsilon 100 -> scale 0.01.
        big = abs(dp_noise(1.0 / 0.01, random.Random(42)))
        small = abs(dp_noise(1.0 / 100.0, random.Random(42)))
        assert big > small


# ---------------------------------------------------------------------------
# 2. Percentile / median / risk math (zero noise)
# ---------------------------------------------------------------------------

class TestOrdinal:
    @pytest.mark.parametrize("n,expected", [
        (1, "1st"), (2, "2nd"), (3, "3rd"), (4, "4th"),
        (11, "11th"), (12, "12th"), (13, "13th"),
        (21, "21st"), (22, "22nd"), (23, "23rd"),
        (103, "103rd"), (0, "0th"),
    ])
    def test_ordinals(self, n, expected):
        assert _ordinal(n) == expected


class TestRiskLevel:
    @pytest.mark.parametrize("percentile,expected", [
        (0.0, "low"), (39.9, "low"),
        (40.0, "moderate"), (74.9, "moderate"),
        (75.0, "high"), (100.0, "high"),
    ])
    def test_boundaries(self, percentile, expected):
        assert risk_level(percentile) == expected


class TestBenchmarkScores:
    def test_exact_percentile_at_peer_value(self):
        # 30: two peers below (10, 20), you sit at 30 -> 2/5 = 40%.
        assert bench(30.0)["percentile"] == 40.0

    def test_zero_score_zero_percentile(self):
        assert bench(0.0)["percentile"] == 0.0

    def test_top_score_full_percentile(self):
        assert bench(100.0)["percentile"] == 100.0

    def test_mid_bin_interpolation(self):
        # 43.75: 3 peers below + 0.75 of your (empty) bin -> 75%.
        assert bench(43.75)["percentile"] == 75.0

    def test_percentile_monotonic_in_score(self):
        scores = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
        percentiles = [bench(float(s))["percentile"] for s in scores]
        assert percentiles == sorted(percentiles)

    def test_median_is_bin_midpoint(self):
        # Cumulative reaches 2.5 at bin 6 (30-35) -> midpoint 32.5.
        assert bench(30.0)["peer_median"] == 32.5

    def test_available_with_exactly_min_peers(self):
        result = bench(50.0, peers=PEERS_5[:MIN_PEERS])
        assert result["available"] is True
        assert result["peer_count"] == MIN_PEERS

    @pytest.mark.parametrize("peers", [
        [], None, "junk", 42,
        [10.0, 20.0, 30.0, 40.0],            # 4 < 5
        [10.0, 20.0],
    ])
    def test_insufficient_peers_refuses(self, peers):
        result = bench(50.0, peers=peers)
        assert result["available"] is False
        assert str(MIN_PEERS) in result["reason"]

    def test_junk_peer_values_filtered(self):
        dirty = [10.0, 20.0, 30.0, 40.0, 50.0,
                 "junk", None, True, float("nan"), [1]]
        result = bench(30.0, peers=dirty)
        assert result["available"] is True
        assert result["peer_count"] == 5

    @pytest.mark.parametrize("score", [None, "junk", True, float("nan")])
    def test_invalid_your_score_refuses(self, score):
        result = bench(score)
        assert result["available"] is False
        assert "score" in result["reason"].lower()

    @pytest.mark.parametrize("score,expected", [
        (150.0, 100.0), (-20.0, 0.0), (100.5, 100.0),
    ])
    def test_scores_clamped_before_ranking(self, score, expected):
        assert bench(score)["score"] == expected

    def test_interpretation_contains_rank_median_epsilon(self):
        result = bench(30.0)
        text = result["interpretation"]
        assert "40th percentile" in text
        assert "32%" in text          # median rounded in prose
        assert "epsilon=1" in text

    def test_risk_levels_from_exact_percentiles(self):
        assert bench(0.0)["risk"] == "low"          # p=0
        assert bench(30.0)["risk"] == "moderate"    # p=40
        assert bench(55.0)["risk"] == "high"        # p=100

    def test_disclosure_fields_always_present(self):
        for result in (bench(30.0), bench(50.0, peers=[])):
            assert result["dp_epsilon"] == 1.0
            assert result["k_anonymity"] == MIN_PEERS
            assert result["noised"] is True

    def test_epsilon_passthrough(self):
        assert bench(30.0, epsilon=0.5)["dp_epsilon"] == 0.5

    def test_deterministic_under_zero_noise(self):
        assert bench(30.0) == bench(30.0)

    def test_seeded_noise_reproducible(self):
        first = benchmark_scores(30.0, PEERS_5, rng=random.Random(7))
        second = benchmark_scores(30.0, PEERS_5, rng=random.Random(7))
        assert first == second

    def test_percentile_bounded_with_real_noise(self):
        for seed in range(5):
            result = benchmark_scores(
                65.0, PEERS_5 * 4, rng=random.Random(seed)
            )
            if result["available"]:
                assert 0.0 <= result["percentile"] <= 100.0
                assert 0.0 <= result["peer_median"] <= 100.0

    def test_peer_list_capped_at_max(self):
        huge = [float(i % 101) for i in range(MAX_PEERS + 250)]
        result = bench(50.0, peers=huge)
        assert result["available"] is True
        # Noisy total from <= MAX_PEERS entries with zero noise:
        assert result["peer_count"] <= MAX_PEERS

    def test_never_raises_on_hostile_inputs(self):
        for score in [None, [], {}, "x"]:
            for peers in [None, "x", [1, "a", None], {}]:
                result = benchmark_scores(score, peers, rng=ZERO)
                assert result["available"] is False
                assert isinstance(result["reason"], str)


# ---------------------------------------------------------------------------
# 3. Peer pool scoping (DB)
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestBenchmarkPeers:
    @pytest.fixture
    def third_mit_user(self, db):
        from django.contrib.auth import get_user_model
        return get_user_model().objects.create_user(
            email="mit2@test.com", username="mit2",
            password="testpass123", university="MIT", role="student",
            email_verified=True,
        )

    def test_own_and_same_institution_excluded(
        self, user, second_user, third_mit_user
    ):
        # user is MIT; second_user is Stanford; third_mit_user is MIT.
        for i in range(3):
            make_scan(user, 10 + i, 5)
        for i in range(2):
            make_scan(third_mit_user, 20 + i, 5)
        for i in range(6):
            make_scan(second_user, 80 + i, 5)
        peers = benchmark_peers(user)
        assert peers["raw_count"] == 6            # Stanford only
        assert all(s >= 80 for s in peers["similarity"])

    def test_incomplete_scans_excluded(self, user, second_user):
        make_scan(second_user, 90, 5, status="pending")
        make_scan(second_user, 90, 5, status="failed")
        make_scan(second_user, 90, 5, status="completed")
        peers = benchmark_peers(user)
        assert peers["raw_count"] == 1

    def test_blank_university_uses_all_others(
        self, premium_user, user, second_user
    ):
        make_scan(premium_user, 33, 5)
        make_scan(user, 44, 5)
        make_scan(second_user, 55, 5)
        peers = benchmark_peers(premium_user)
        assert peers["raw_count"] == 2

    def test_returns_both_dimensions(self, user, second_user):
        for i in range(5):
            make_scan(second_user, 50 + i, 20 + i)
        peers = benchmark_peers(user)
        assert len(peers["similarity"]) == 5
        assert len(peers["ai"]) == 5


# ---------------------------------------------------------------------------
# 4. High-level helpers (DB)
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestBenchmarkHelpers:
    def test_benchmark_scan_shape(self, user, second_user):
        for i in range(5):
            make_scan(second_user, 40 + i, 10 + i)
        scan = make_scan(user, 65, 12)
        result = benchmark_scan(scan, user, rng=ZERO)
        assert result["success"] is True
        assert result["input"] == {
            "source": "scan", "scan_id": scan.id,
            "similarity": 65.0, "ai_score": 12.0,
        }
        assert result["similarity"]["available"] is True
        assert result["ai"]["available"] is True
        assert result["ai"]["score"] == 12.0

    def test_benchmark_score_shape(self, user, second_user):
        for i in range(5):
            make_scan(second_user, 40 + i, 10 + i)
        result = benchmark_score(65.0, user, rng=ZERO)
        assert result["input"] == {"source": "score", "score": 65.0}
        assert result["ai"] is None
        assert result["similarity"]["available"] is True

    def test_no_peers_still_succeeds(self, user):
        result = benchmark_score(65.0, user, rng=ZERO)
        assert result["success"] is True
        assert result["similarity"]["available"] is False
        assert "reason" in result["similarity"]


# ---------------------------------------------------------------------------
# 5. Endpoint contract (DB)
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestBenchmarkEndpoint:
    def test_unauthenticated_rejected(self, api_client):
        resp = api_client.post(URL, {"score": 50}, format="json")
        assert resp.status_code in (401, 403)

    def test_unverified_email_rejected(self, api_client, db):
        from django.contrib.auth import get_user_model
        unverified = get_user_model().objects.create_user(
            email="unverified3@test.com", username="unverified3",
            password="testpass123", email_verified=False,
        )
        api_client.force_authenticate(user=unverified)
        resp = api_client.post(URL, {"score": 50}, format="json")
        assert resp.status_code == 403
        assert "verify" in str(resp.data).lower()

    @pytest.mark.parametrize("body", [[1, 2, 3], "string", 42, None])
    def test_non_object_body_400(self, auth_client, body):
        resp = auth_client.post(URL, body, format="json")
        assert resp.status_code == 400

    @pytest.mark.parametrize("body", [
        {}, {"scan_id": 1, "score": 50},     # none, and both
    ])
    def test_exactly_one_input_required(self, auth_client, body):
        resp = auth_client.post(URL, body, format="json")
        assert resp.status_code == 400
        assert "exactly one" in resp.data["error"]

    @pytest.mark.parametrize("bad_scan", ["x", [1], True, 3.14, None])
    def test_bad_scan_id_400(self, auth_client, bad_scan):
        if bad_scan is None:
            # scan_id: null counts as "not provided" -> exactly-one error
            resp = auth_client.post(URL, {"scan_id": None}, format="json")
            assert resp.status_code == 400
            return
        resp = auth_client.post(URL, {"scan_id": bad_scan}, format="json")
        assert resp.status_code == 400

    @pytest.mark.parametrize("bad_score", ["junk", True, [50], {"s": 1}])
    def test_bad_score_400(self, auth_client, bad_score):
        resp = auth_client.post(URL, {"score": bad_score}, format="json")
        assert resp.status_code == 400

    @pytest.mark.parametrize("bad_score", [150, -1, 100.0000001])
    def test_out_of_range_score_400(self, auth_client, bad_score):
        # NOTE: NaN/Inf cannot travel over JSON at all (DRF refuses to
        # encode them), so boundary enforcement for them lives in
        # ``benchmark_scores`` — covered in the pure-function tests.
        resp = auth_client.post(URL, {"score": bad_score}, format="json")
        assert resp.status_code == 400

    @pytest.mark.parametrize("score", [0, 50, 100, 33.5])
    def test_valid_scores_accepted(self, auth_client, score, monkeypatch):
        monkeypatch.setattr(
            "services.benchmark.dp_noise",
            lambda scale, rng=None: 0.0,
        )
        resp = auth_client.post(URL, {"score": score}, format="json")
        assert resp.status_code == 200, resp.data
        assert resp.data["input"]["source"] == "score"
        assert resp.data["ai"] is None

    def test_foreign_scan_404_identical_to_missing(
        self, auth_client, second_user
    ):
        foreign = make_scan(second_user, 50, 10)
        missing = auth_client.post(URL, {"scan_id": 999_999},
                                   format="json")
        resp = auth_client.post(URL, {"scan_id": foreign.id},
                                format="json")
        assert resp.status_code == 404
        assert resp.data == missing.data

    @pytest.mark.parametrize("bad_status", ["pending", "processing",
                                            "failed"])
    def test_incomplete_scan_400(self, auth_client, user, bad_status):
        scan = make_scan(user, 50, 10, status=bad_status)
        resp = auth_client.post(URL, {"scan_id": scan.id}, format="json")
        assert resp.status_code == 400

    def test_happy_path_with_scan(self, auth_client, user, second_user,
                                  monkeypatch):
        monkeypatch.setattr(
            "services.benchmark.dp_noise",
            lambda scale, rng=None: 0.0,
        )
        for i in range(6):
            make_scan(second_user, 30 + i * 10, 5 + i)
        scan = make_scan(user, 65, 12)
        resp = auth_client.post(URL, {"scan_id": scan.id}, format="json")
        assert resp.status_code == 200, resp.data
        data = resp.data
        assert set(data) == {"success", "input", "similarity", "ai"}
        assert data["success"] is True
        assert data["similarity"]["available"] is True
        assert 0 <= data["similarity"]["percentile"] <= 100
        assert data["similarity"]["risk"] in ("low", "moderate", "high")
        assert isinstance(data["similarity"]["interpretation"], str)
        assert data["similarity"]["dp_epsilon"] == 1.0
        assert data["similarity"]["k_anonymity"] == MIN_PEERS
        assert data["similarity"]["noised"] is True
        assert data["ai"]["available"] is True
        assert data["similarity"]["peer_count"] == 6

    def test_privacy_floor_yields_200_not_error(
        self, auth_client, user
    ):
        resp = auth_client.post(URL, {"score": 75}, format="json")
        assert resp.status_code == 200
        assert resp.data["similarity"]["available"] is False
        assert "reason" in resp.data["similarity"]

    def test_never_calls_the_llm(self, auth_client, monkeypatch):
        with patch("services.groq_service._call_groq") as llm:
            resp = auth_client.post(URL, {"score": 40}, format="json")
        assert resp.status_code in (200, 400)
        llm.assert_not_called()

    def test_never_touches_the_network(self, auth_client):
        import requests.sessions

        with patch.object(
            requests.sessions.Session, "request",
            side_effect=AssertionError("offline only"),
        ):
            resp = auth_client.post(URL, {"score": 40}, format="json")
        assert resp.status_code in (200, 400)

    def test_response_json_serialisable(
        self, auth_client, user, second_user, monkeypatch
    ):
        monkeypatch.setattr(
            "services.benchmark.dp_noise",
            lambda scale, rng=None: 0.0,
        )
        for i in range(5):
            make_scan(second_user, 40 + i, 5)
        scan = make_scan(user, 55, 9)
        resp = auth_client.post(URL, {"scan_id": scan.id}, format="json")
        payload = json.dumps(resp.json())
        assert json.loads(payload)["success"] is True

    def test_deterministic_with_no_noise(
        self, auth_client, user, second_user, monkeypatch
    ):
        monkeypatch.setattr(
            "services.benchmark.dp_noise",
            lambda scale, rng=None: 0.0,
        )
        for i in range(5):
            make_scan(second_user, 40 + i, 5)
        scan = make_scan(user, 55, 9)
        first = auth_client.post(URL, {"scan_id": scan.id}, format="json")
        second = auth_client.post(URL, {"scan_id": scan.id}, format="json")
        assert first.data == second.data

    def test_same_institution_scans_never_count_as_peers(
        self, auth_client, user, second_user, db, monkeypatch
    ):
        from django.contrib.auth import get_user_model
        monkeypatch.setattr(
            "services.benchmark.dp_noise",
            lambda scale, rng=None: 0.0,
        )
        mit_peer = get_user_model().objects.create_user(
            email="mit3@test.com", username="mit3",
            password="testpass123", university="MIT",
            email_verified=True,
        )
        for i in range(4):
            make_scan(mit_peer, 10 + i, 5)       # same institution
        for i in range(5):
            make_scan(second_user, 90 + i % 10, 5)  # Stanford
        scan = make_scan(user, 50, 5)
        resp = auth_client.post(URL, {"scan_id": scan.id}, format="json")
        assert resp.status_code == 200
        assert resp.data["similarity"]["peer_count"] == 5

    def test_throttle_scope_is_benchmark(self):
        from plagiarism.benchmark_views import ScoreBenchmarkView
        assert ScoreBenchmarkView.throttle_scope == "benchmark"
