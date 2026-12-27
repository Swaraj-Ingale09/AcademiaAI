"""Extreme-condition tests for Predictive Integrity Analytics (PIA)
(ultimate-feature-enhancement-plan #1).

Contracts locked here:
  1. ``extract_features`` / ``feature_vector`` are deterministic and
     total: emoji-only, RTL, no-punctuation and non-string input never
     raise; every float is finite; the vector is exactly
     len(MODEL_FEATURES) long.
  2. ``similarity_heuristic`` is monotonic in the ways that matter —
     more citations -> lower risk, more quotes -> lower risk, higher
     burstiness -> lower risk, more AI phrases -> higher risk — and is
     bounded 0-100 even for absurd/NaN/inf feature values.
  3. ``ai_signal`` never raises: a broken AIDetector degrades to the
     deterministic heuristic, and the result is always 0-100.
  4. Training uses ONLY the requesting user's own completed scans
     (>= MIN_WORDS words, non-null targets). Junk scans (pending,
     failed, tiny text) are excluded from the count. With < 10 usable
     rows the engine is ``heuristic``; with >= 10 it is ``trained``
     (sklearn LinearRegression x2) with confidence 0.40-0.95. sklearn
     missing or fit failure degrades to ``heuristic`` silently.
  5. Percentile ranks against peer SCORES only (same-university pool
     when >= 3 exist, else global; never other users' text).
  6. The response contract is stable: success, model, predicted_*,
     percentile, confidence, training_scans, factors (6, sorted by
     risk), recommendations (always non-empty), early_warning,
     warning_reasons, word_count.
  7. Endpoint: authenticated + email-verified; JSON-object body only;
     >= 20 words; <= 100,000 chars (both boundaries exact); it NEVER
     calls the LLM or any network socket (PIA is fully offline).
"""

import json
import math
from types import SimpleNamespace

import pytest
from unittest.mock import patch

from ml import pia
from ml.pia import (
    MODEL_FEATURES,
    ai_signal,
    build_factors,
    build_recommendations,
    extract_features,
    feature_vector,
    fit_predict,
    percentile_pool,
    predict,
    similarity_heuristic,
    _percentile_of,
)

URL = "/api/plagiarism/predict/"

# 9 whitespace tokens per repetition — x3 => 27 tokens (>= 20 words even
# though WORD_RE finds no Latin characters; the validator counts splits).
ARABIC_TEXT = (
    "\u0647\u0630\u0627 \u0646\u0635 \u0639\u0631\u0628\u064a "
    "\u0643\u0627\u0641\u064a \u0644\u0627\u062e\u062a\u0628\u0627\u0631 "
    "\u0643\u0627\u0641\u064a \u0644\u0627\u062e\u062a\u0628\u0627\u0631 "
) * 3

AI_TEXT = (
    "Furthermore, this comprehensive analysis demonstrates a paradigm "
    "shift in the multifaceted landscape of modern research. Moreover, "
    "it is important to note that cutting-edge methods play a crucial "
    "role in today's world. In conclusion, the tapestry of evidence "
    "reveals profound implications for the realm of science."
)

HUMAN_TEXT = (
    "The dog barked at the mailman every morning while the cat slept "
    "on the warm windowsill upstairs. My neighbor planted tomatoes "
    "last spring and the rabbits ate half of them before she noticed."
)

PLAIN_FEATURES = {
    "word_count": 300,
    "sentence_count": 15,
    "avg_sentence_length": 20.0,
    "sentence_length_std": 8.0,
    "vocab_richness": 0.60,
    "citations_per_100w": 3.0,
    "quote_fraction": 0.05,
    "ai_phrase_density": 1.0,
    "punctuation_rate": 4.0,
    "paragraph_count": 4,
}


def base_features(**overrides) -> dict:
    return {**PLAIN_FEATURES, **overrides}


def training_text(i: int) -> str:
    """38-word sample with per-iteration variance (>= 20 words)."""
    return (
        f"Study number {i} demonstrates that scaling laws hold across "
        "regimes. Evidence also shows that data quality matters greatly "
        "for final performance. Researchers therefore recommend careful "
        f"validation splits in iteration {i}. Regularization techniques "
        "reduce overfitting in production systems reliably."
    )


def make_scan(db_user, text, sim, ai, status="completed"):
    from plagiarism.models import PlagiarismScan
    return PlagiarismScan.objects.create(
        user=db_user,
        document_name="essay.docx",
        original_text=text,
        overall_score=sim,
        ai_generated_score=ai,
        status=status,
    )


def fake_row(i: int) -> SimpleNamespace:
    return SimpleNamespace(
        original_text=training_text(i),
        overall_score=10.0 + i * 7.0,
        ai_generated_score=5.0 + i * 5.0,
    )


# ---------------------------------------------------------------------------
# 1. extract_features — total, bounded, deterministic
# ---------------------------------------------------------------------------

class TestExtractFeatures:
    @pytest.mark.parametrize("text", [
        None, 42, 3.14, [], {"t": 1}, b"bytes", True, "",
        "   \n\t  ",
    ])
    def test_hostile_non_string_input_never_raises(self, text):
        features = extract_features(text)
        assert features["word_count"] == 0
        assert features["sentence_count"] == 0
        for value in features.values():
            if isinstance(value, float):
                assert math.isfinite(value)

    @pytest.mark.parametrize("text", [
        "\U0001F600 \U0001F680 " * 40,           # emoji only
        ARABIC_TEXT,                              # RTL Arabic
        "no punctuation at all just words forever " * 3,
        "one\ttwo\nthree\r\nfour " * 5,             # exotic whitespace
    ])
    def test_hostile_unicode_text_never_raises(self, text):
        features = extract_features(text)
        assert features["word_count"] > 0
        for value in features.values():
            if isinstance(value, float):
                assert math.isfinite(value)
            if isinstance(value, int):
                assert value >= 0

    def test_deterministic(self):
        assert extract_features(AI_TEXT) == extract_features(AI_TEXT)

    def test_parenthetical_author_year_counted(self):
        text = (
            "Prior work establishes the baseline effect clearly (Smith, "
            "2020) and later confirms it independently (Lee, 2019). "
            "Additional evidence therefore supports the conclusion that "
            "measurable differences persist across replications here."
        )
        features = extract_features(text)
        assert features["citations_per_100w"] > 0

    def test_numeric_bracket_citations_counted(self):
        text = (
            "Prior work establishes the baseline effect clearly [12] and "
            "later confirms it independently [1-3, 7]. Evidence "
            "therefore supports the conclusion stated by researchers."
        )
        features = extract_features(text)
        assert features["citations_per_100w"] > 0

    def test_no_citations_means_zero_density(self):
        features = extract_features(HUMAN_TEXT)
        assert features["citations_per_100w"] == 0.0

    def test_quote_fraction_positive_only_with_quotes(self):
        quoted = extract_features(f'He said "{HUMAN_TEXT}" and left.')
        plain = extract_features(HUMAN_TEXT)
        assert quoted["quote_fraction"] > 0
        assert plain["quote_fraction"] == 0.0

    def test_ai_phrase_density_positive_for_ai_text(self):
        assert extract_features(AI_TEXT)["ai_phrase_density"] > 0

    def test_ai_phrase_density_zero_for_plain_human_text(self):
        assert extract_features(HUMAN_TEXT)["ai_phrase_density"] == 0.0

    def test_sentence_split_on_punctuation_and_blank_lines(self):
        text = "First sentence here is long enough. Second one also.\n\nThird paragraph sentence exists."
        features = extract_features(text)
        assert features["sentence_count"] >= 3
        assert features["paragraph_count"] == 2

    def test_no_punctuation_single_sentence_zero_std(self):
        features = extract_features("just words flowing without any stops " * 3)
        assert features["sentence_count"] == 1
        assert features["sentence_length_std"] == 0.0

    def test_vocab_richness_bounds(self):
        features = extract_features("alpha beta gamma delta " * 10)
        assert 0.0 < features["vocab_richness"] <= 1.0

    def test_extremely_long_text_is_bounded_and_fast(self):
        text = ("Sentence with many varied words demonstrates things. " * 4000)
        features = extract_features(text)
        assert features["word_count"] > 20_000
        assert math.isfinite(features["avg_sentence_length"])


# ---------------------------------------------------------------------------
# 2. feature_vector — fixed length, finite
# ---------------------------------------------------------------------------

class TestFeatureVector:
    def test_length_locked(self):
        assert len(MODEL_FEATURES) == 10
        assert len(feature_vector(extract_features(AI_TEXT))) == 10

    @pytest.mark.parametrize("text", [
        None, "\U0001F600 " * 50, "plain words with no punctuation " * 4,
        AI_TEXT,
    ])
    def test_all_values_finite_for_hostile_text(self, text):
        vector = feature_vector(extract_features(text))
        assert all(math.isfinite(v) for v in vector)

    def test_word_count_log_monotonic(self):
        small = feature_vector(extract_features("one two three four five " * 2))
        large = feature_vector(extract_features("one two three four five " * 40))
        assert small[0] < large[0]

    def test_named_indices_match_order(self):
        # log_word_count must be index 0 (documented order).
        assert MODEL_FEATURES[0] == "log_word_count"
        assert MODEL_FEATURES[5] == "citations_per_100w"


# ---------------------------------------------------------------------------
# 3. similarity_heuristic — monotonic + bounded
# ---------------------------------------------------------------------------

class TestSimilarityHeuristic:
    def test_more_citations_means_lower_risk(self):
        no_cites = similarity_heuristic(base_features(citations_per_100w=0))
        many_cites = similarity_heuristic(base_features(citations_per_100w=10))
        assert many_cites < no_cites

    def test_citation_monotonic_across_steps(self):
        steps = [0, 1, 2, 4, 8]
        values = [
            similarity_heuristic(base_features(citations_per_100w=c))
            for c in steps
        ]
        assert values == sorted(values, reverse=True)

    def test_more_quotes_means_lower_risk(self):
        no_quotes = similarity_heuristic(base_features(quote_fraction=0))
        many_quotes = similarity_heuristic(base_features(quote_fraction=0.3))
        assert many_quotes < no_quotes

    def test_higher_burstiness_means_lower_risk(self):
        uniform = similarity_heuristic(base_features(sentence_length_std=1))
        varied = similarity_heuristic(base_features(sentence_length_std=15))
        assert varied < uniform

    def test_mid_range_burstiness_interpolates(self):
        low = similarity_heuristic(base_features(sentence_length_std=3))
        mid = similarity_heuristic(base_features(sentence_length_std=7.5))
        high = similarity_heuristic(base_features(sentence_length_std=12))
        assert low > mid > high

    def test_repetitive_vocabulary_raises_risk(self):
        poor = similarity_heuristic(base_features(vocab_richness=0.3))
        rich = similarity_heuristic(base_features(vocab_richness=0.65))
        assert poor > rich

    def test_more_ai_phrases_raises_risk(self):
        clean = similarity_heuristic(base_features(ai_phrase_density=0))
        noisy = similarity_heuristic(base_features(ai_phrase_density=6))
        assert noisy > clean

    @pytest.mark.parametrize("overrides", [
        dict(citations_per_100w=1e9, quote_fraction=1e9,
             sentence_length_std=1e9, vocab_richness=0,
             ai_phrase_density=1e9),
        dict(citations_per_100w=-5, quote_fraction=-5,
             sentence_length_std=-100, vocab_richness=-1,
             ai_phrase_density=-10),
        dict(sentence_length_std=float("nan"), vocab_richness=float("nan"),
             citations_per_100w=float("inf"),
             quote_fraction=float("-inf"), ai_phrase_density=float("nan")),
        dict(word_count=-1e9, sentence_count=0, paragraph_count=-5,
             avg_sentence_length=1e18),
    ])
    def test_absurd_features_stay_bounded(self, overrides):
        score = similarity_heuristic(base_features(**overrides))
        assert math.isfinite(score)
        assert 0.0 <= score <= 100.0

    def test_deterministic(self):
        assert (similarity_heuristic(PLAIN_FEATURES)
                == similarity_heuristic(PLAIN_FEATURES))


# ---------------------------------------------------------------------------
# 4. ai_signal — never raises, bounded
# ---------------------------------------------------------------------------

class TestAISignal:
    @pytest.mark.parametrize("text", [
        "word " * 50, AI_TEXT, HUMAN_TEXT, "\U0001F600 " * 60, None, 42,
    ])
    def test_bounded_0_100(self, text):
        score = ai_signal(text)
        assert math.isfinite(score)
        assert 0.0 <= score <= 100.0

    def test_broken_detector_degrades_to_heuristic(self, monkeypatch):
        class Broken:
            def __init__(self):
                raise RuntimeError("model file corrupt")

        monkeypatch.setattr("ml.ai_detector.AIDetector", Broken)
        score = ai_signal(AI_TEXT)
        assert 0.0 <= score <= 100.0

    def test_detector_failure_path_is_deterministic(self, monkeypatch):
        class Broken:
            def __init__(self):
                raise RuntimeError("boom")

        monkeypatch.setattr("ml.ai_detector.AIDetector", Broken)
        assert ai_signal(AI_TEXT) == ai_signal(AI_TEXT)

    def test_ai_text_scores_above_plain_text(self):
        assert ai_signal(AI_TEXT) > ai_signal(HUMAN_TEXT)


# ---------------------------------------------------------------------------
# 5. factors + recommendations
# ---------------------------------------------------------------------------

class TestFactorsAndRecommendations:
    def test_six_factors_sorted_by_risk_desc(self):
        factors = build_factors(PLAIN_FEATURES)
        assert len(factors) == 6
        risks = [f["risk"] for f in factors]
        assert risks == sorted(risks, reverse=True)

    def test_factor_names_locked(self):
        names = {f["factor"] for f in build_factors(PLAIN_FEATURES)}
        assert names == {
            "citation_density", "quote_attribution", "burstiness",
            "vocabulary_richness", "ai_phrase_density", "sentence_length",
        }

    def test_all_risks_within_0_100(self):
        for overrides in [
            dict(citations_per_100w=1e9, vocab_richness=0,
                 sentence_length_std=0, ai_phrase_density=1e9),
            dict(citations_per_100w=0, vocab_richness=1,
                 sentence_length_std=50, ai_phrase_density=0),
        ]:
            for f in build_factors(base_features(**overrides)):
                assert 0 <= f["risk"] <= 100
                assert isinstance(f["note"], str) and f["note"]

    def test_nan_features_never_crash_factors(self):
        hostile = base_features(
            sentence_length_std=float("nan"),
            vocab_richness=float("nan"),
            quote_fraction=float("inf"),
        )
        factors = build_factors(hostile)
        assert len(factors) == 6
        assert all(math.isfinite(f["risk"]) for f in factors)

    def test_low_citations_raise_citation_density_risk(self):
        zero_cite = next(f for f in build_factors(
            base_features(citations_per_100w=0))
            if f["factor"] == "citation_density")
        many_cite = next(f for f in build_factors(
            base_features(citations_per_100w=10))
            if f["factor"] == "citation_density")
        assert zero_cite["risk"] > many_cite["risk"]

    def test_recommendations_always_non_empty(self):
        recs = build_recommendations(PLAIN_FEATURES)
        assert recs and all(isinstance(r, str) and r for r in recs)

    def test_risky_text_gets_citation_advice(self):
        risky = base_features(citations_per_100w=0, quote_fraction=0,
                              sentence_length_std=1, vocab_richness=0.2,
                              ai_phrase_density=8)
        recs = build_recommendations(risky)
        assert any("citation" in r.lower() for r in recs)
        assert len(recs) <= 5

    def test_healthy_text_gets_generic_advice(self):
        healthy = base_features(citations_per_100w=10, quote_fraction=0.3,
                                sentence_length_std=14, vocab_richness=0.8,
                                ai_phrase_density=0, avg_sentence_length=22)
        recs = build_recommendations(healthy)
        assert len(recs) == 1
        assert "No urgent integrity issues" in recs[0]

    def test_recommendations_deterministic(self):
        assert (build_recommendations(PLAIN_FEATURES)
                == build_recommendations(PLAIN_FEATURES))


# ---------------------------------------------------------------------------
# 6. Training machinery
# ---------------------------------------------------------------------------

class TestTraining:
    def test_fit_predict_needs_ten_rows(self):
        rows = [fake_row(i) for i in range(9)]
        assert fit_predict(rows, extract_features(training_text(99))) is None

    def test_fit_predict_zero_rows(self):
        assert fit_predict([], extract_features(training_text(1))) is None

    def test_fit_predict_happy_path(self):
        rows = [fake_row(i) for i in range(10)]
        result = fit_predict(rows, extract_features(training_text(50)))
        assert result is not None
        pred_sim, pred_ai, confidence, r2 = result
        assert 0.0 <= pred_sim <= 100.0
        assert 0.0 <= pred_ai <= 100.0
        assert 0.40 <= confidence <= 0.95
        assert math.isfinite(r2)

    def test_fit_predict_deterministic(self):
        rows = [fake_row(i) for i in range(10)]
        features = extract_features(training_text(7))
        assert fit_predict(rows, features) == fit_predict(rows, features)

    def test_sklearn_unavailable_degrades(self, monkeypatch):
        monkeypatch.setattr(pia, "_sklearn_available", False)
        rows = [fake_row(i) for i in range(10)]
        assert fit_predict(rows, extract_features(training_text(1))) is None

    def test_fit_exception_degrades_to_none(self, monkeypatch):
        class Exploding:
            def __init__(self):
                raise RuntimeError("blas failure")

        monkeypatch.setattr(pia, "LinearRegression", Exploding)
        rows = [fake_row(i) for i in range(10)]
        assert fit_predict(rows, extract_features(training_text(1))) is None

    @pytest.mark.parametrize("values,pred,expected", [
        ([10, 20, 30], 25, 67),   # 2 of 3 at or below
        ([10, 20, 30], 5, 0),
        ([10, 20, 30], 30, 100),
        ([10, 20, 30], 500, 100),
        ([50], 49, 0),
        ([50], 50, 100),
    ])
    def test_percentile_math(self, values, pred, expected):
        assert _percentile_of(values, pred) == expected

    def test_percentile_empty_pool_none(self):
        assert _percentile_of([], 50) is None

    @pytest.mark.django_db
    def test_training_rows_excludes_junk(self, user):
        for i in range(6):
            make_scan(user, training_text(i), 30 + i, 20 + i)
        make_scan(user, "tiny text", 90, 90, status="pending")
        make_scan(user, training_text(7), 90, 90, status="failed")
        make_scan(user, "too short to count here.", 90, 90)
        rows = pia.training_rows(user)
        assert len(rows) == 6

    @pytest.mark.django_db
    def test_training_rows_never_reads_other_users(self, user, second_user):
        for i in range(12):
            make_scan(second_user, training_text(i), 50, 50)
        assert pia.training_rows(user) == []

    @pytest.mark.django_db
    def test_training_rows_none_user(self, db):
        assert pia.training_rows(None) == []


# ---------------------------------------------------------------------------
# 7. Percentile pool scoping
# ---------------------------------------------------------------------------

class TestPercentilePool:
    @pytest.mark.django_db
    def test_same_university_pool_preferred(self, user, second_user):
        # user is MIT (conftest); give MIT 3 scores and Stanford 2.
        for i in range(3):
            make_scan(user, training_text(i), 10 + i, 5)
        for i in range(2):
            make_scan(second_user, training_text(i), 90 + i, 5)
        pool = percentile_pool(user)
        assert sorted(pool) == [10.0, 11.0, 12.0]  # scores only, MIT only

    @pytest.mark.django_db
    def test_small_university_pool_falls_back_global(
        self, user, second_user
    ):
        make_scan(user, training_text(0), 20, 5)          # 1 MIT only
        for i in range(4):
            make_scan(second_user, training_text(i), 80 + i, 5)
        pool = percentile_pool(user)
        assert len(pool) == 5                              # global fallback

    @pytest.mark.django_db
    def test_no_university_uses_global(self, premium_user, user):
        make_scan(premium_user, training_text(0), 33, 5)   # no university
        make_scan(user, training_text(1), 44, 5)
        pool = percentile_pool(premium_user)
        assert sorted(pool) == [33.0, 44.0]

    @pytest.mark.django_db
    def test_none_user_uses_global(self, user):
        make_scan(user, training_text(0), 12, 5)
        assert percentile_pool(None) == [12.0]


# ---------------------------------------------------------------------------
# 8. predict() orchestration
# ---------------------------------------------------------------------------

class TestPredict:
    def test_cold_start_contract(self):
        result = predict("plain words " * 10, user=None)
        assert result["success"] is True
        assert result["model"] == "heuristic"
        assert result["percentile"] is None
        assert result["training_scans"] == 0
        assert 0.0 <= result["predicted_similarity"] <= 100.0
        assert 0.0 <= result["predicted_ai"] <= 100.0
        assert 0.0 < result["confidence"] <= 0.5
        assert len(result["factors"]) == 6
        assert result["recommendations"]
        assert isinstance(result["early_warning"], bool)
        assert isinstance(result["warning_reasons"], list)
        assert result["word_count"] == 20

    def test_cold_start_deterministic(self):
        first = predict(AI_TEXT, user=None)
        second = predict(AI_TEXT, user=None)
        assert first == second

    def test_keys_locked(self):
        expected = {
            "success", "model", "predicted_similarity", "predicted_ai",
            "percentile", "confidence", "training_scans", "factors",
            "recommendations", "early_warning", "warning_reasons",
            "word_count",
        }
        assert set(predict(AI_TEXT, user=None)) == expected

    @pytest.mark.django_db
    def test_three_scans_still_heuristic(self, user):
        for i in range(3):
            make_scan(user, training_text(i), 20 + i, 10 + i)
        result = predict(AI_TEXT, user=user)
        assert result["model"] == "heuristic"
        assert result["training_scans"] == 3
        assert result["percentile"] is None

    @pytest.mark.django_db
    def test_nine_valid_plus_junk_below_threshold(self, user):
        for i in range(9):
            make_scan(user, training_text(i), 20 + i, 10 + i)
        make_scan(user, "junk", 99, 99, status="pending")
        make_scan(user, "also junk", 99, 99, status="failed")
        result = predict(AI_TEXT, user=user)
        assert result["model"] == "heuristic"
        assert result["training_scans"] == 9

    @pytest.mark.django_db
    def test_ten_scans_trains_model(self, user):
        for i in range(10):
            make_scan(user, training_text(i), 10 + i * 7, 5 + i * 5)
        result = predict(AI_TEXT, user=user)
        assert result["model"] == "trained"
        assert result["training_scans"] == 10
        assert isinstance(result["percentile"], int)
        assert 0 <= result["percentile"] <= 100
        assert 0.40 <= result["confidence"] <= 0.95
        assert 0.0 <= result["predicted_similarity"] <= 100.0
        assert 0.0 <= result["predicted_ai"] <= 100.0

    @pytest.mark.django_db
    def test_trained_result_deterministic(self, user):
        for i in range(10):
            make_scan(user, training_text(i), 10 + i * 7, 5 + i * 5)
        assert predict(AI_TEXT, user=user) == predict(AI_TEXT, user=user)

    @pytest.mark.django_db
    def test_other_users_scans_do_not_train_your_model(
        self, user, second_user
    ):
        for i in range(12):
            make_scan(second_user, training_text(i), 70, 30)
        result = predict(AI_TEXT, user=user)
        assert result["model"] == "heuristic"
        assert result["training_scans"] == 0

    def test_early_warning_similarity_threshold(self, monkeypatch):
        monkeypatch.setattr(pia, "similarity_heuristic", lambda f: 75.0)
        result = predict(AI_TEXT, user=None)
        assert result["predicted_similarity"] == 75.0
        assert result["early_warning"] is True
        assert any("similarity" in r.lower() for r in result["warning_reasons"])

    def test_early_warning_ai_threshold(self, monkeypatch):
        monkeypatch.setattr(pia, "ai_signal", lambda t: 95.0)
        result = predict(AI_TEXT, user=None)
        assert result["predicted_ai"] == 95.0
        assert result["early_warning"] is True
        assert any("AI-likelihood" in r for r in result["warning_reasons"])

    def test_both_thresholds_two_reasons(self, monkeypatch):
        monkeypatch.setattr(pia, "similarity_heuristic", lambda f: 90.0)
        monkeypatch.setattr(pia, "ai_signal", lambda t: 88.0)
        result = predict(AI_TEXT, user=None)
        assert result["early_warning"] is True
        assert len(result["warning_reasons"]) == 2

    def test_no_warning_when_below_thresholds(self, monkeypatch):
        monkeypatch.setattr(pia, "similarity_heuristic", lambda f: 42.0)
        monkeypatch.setattr(pia, "ai_signal", lambda t: 33.0)
        result = predict(AI_TEXT, user=None)
        assert result["early_warning"] is False
        assert result["warning_reasons"] == []

    @pytest.mark.parametrize("text", [
        "\U0001F600 " * 30,
        ARABIC_TEXT,
        AI_TEXT,
    ])
    def test_predict_never_raises_on_hostile_text(self, text):
        result = predict(text, user=None)
        assert result["success"] is True
        assert math.isfinite(result["predicted_similarity"])
        assert math.isfinite(result["predicted_ai"])


# ---------------------------------------------------------------------------
# 9. Endpoint contract (DB)
# ---------------------------------------------------------------------------

@pytest.mark.django_db
class TestPredictEndpoint:
    def test_unauthenticated_rejected(self, api_client):
        resp = api_client.post(URL, {"text": AI_TEXT}, format="json")
        assert resp.status_code in (401, 403)

    def test_unverified_email_rejected(self, api_client, db):
        from django.contrib.auth import get_user_model
        unverified = get_user_model().objects.create_user(
            email="unverified@test.com", username="unverified",
            password="testpass123", email_verified=False,
        )
        api_client.force_authenticate(user=unverified)
        resp = api_client.post(URL, {"text": AI_TEXT}, format="json")
        assert resp.status_code == 403
        assert "verify" in str(resp.data).lower()

    @pytest.mark.parametrize("body", [
        [1, 2, 3], "just a string", 42, None, True,
    ])
    def test_non_object_body_400(self, auth_client, body, monkeypatch):
        called = []
        monkeypatch.setattr(
            "plagiarism.pia_views.predict",
            lambda *a, **k: called.append(1) or {},
        )
        resp = auth_client.post(URL, body, format="json")
        assert resp.status_code == 400
        assert not called

    @pytest.mark.parametrize("text", [None, 123, ["a"], {"t": 1}, True])
    def test_non_string_text_400(self, auth_client, text, monkeypatch):
        called = []
        monkeypatch.setattr(
            "plagiarism.pia_views.predict",
            lambda *a, **k: called.append(1) or {},
        )
        resp = auth_client.post(URL, {"text": text}, format="json")
        assert resp.status_code == 400
        assert not called

    def test_nineteen_words_rejected(self, auth_client):
        resp = auth_client.post(URL, {"text": "word " * 19}, format="json")
        assert resp.status_code == 400
        assert "20 words" in resp.data["error"]

    def test_exactly_twenty_words_accepted(self, auth_client):
        resp = auth_client.post(URL, {"text": "word " * 20}, format="json")
        assert resp.status_code == 200, resp.data
        assert resp.data["word_count"] == 20

    def test_exactly_max_chars_accepted(self, auth_client):
        # "word " * 20000 == exactly 100,000 characters.
        resp = auth_client.post(URL, {"text": "word " * 20000},
                                format="json")
        assert resp.status_code == 200, resp.data

    def test_one_char_over_max_rejected(self, auth_client):
        resp = auth_client.post(URL, {"text": "word " * 20000 + "x"},
                                format="json")
        assert resp.status_code == 400
        assert "100,000" in resp.data["error"]

    def test_happy_path_contract(self, auth_client):
        resp = auth_client.post(URL, {"text": AI_TEXT}, format="json")
        assert resp.status_code == 200, resp.data
        data = resp.data
        assert data["success"] is True
        assert data["model"] in ("heuristic", "trained")
        assert 0 <= data["predicted_similarity"] <= 100
        assert 0 <= data["predicted_ai"] <= 100
        assert data["percentile"] is None or (
            isinstance(data["percentile"], int)
            and 0 <= data["percentile"] <= 100
        )
        assert 0 < data["confidence"] <= 1
        assert isinstance(data["training_scans"], int)
        assert len(data["factors"]) == 6
        risks = [f["risk"] for f in data["factors"]]
        assert risks == sorted(risks, reverse=True)
        assert data["recommendations"]
        assert isinstance(data["early_warning"], bool)

    def test_response_json_serialisable(self, auth_client):
        resp = auth_client.post(URL, {"text": AI_TEXT}, format="json")
        payload = json.dumps(resp.json())
        assert json.loads(payload)["success"] is True

    def test_endpoint_deterministic(self, auth_client):
        first = auth_client.post(URL, {"text": AI_TEXT}, format="json")
        second = auth_client.post(URL, {"text": AI_TEXT}, format="json")
        assert first.data == second.data

    @pytest.mark.parametrize("text", [
        "\U0001F600 " * 30,
        ARABIC_TEXT,
        "word " * 500,
    ])
    def test_hostile_text_200_never_500(self, auth_client, text):
        resp = auth_client.post(URL, {"text": text}, format="json")
        assert resp.status_code == 200, resp.data
        assert 0 <= resp.data["predicted_similarity"] <= 100

    def test_never_calls_the_llm(self, auth_client, monkeypatch):
        with patch("services.groq_service._call_groq") as llm:
            resp = auth_client.post(URL, {"text": AI_TEXT}, format="json")
        assert resp.status_code == 200
        llm.assert_not_called()

    def test_never_touches_the_network(self, auth_client):
        import requests.sessions

        with patch.object(
            requests.sessions.Session, "request",
            side_effect=AssertionError("PIA must be fully offline"),
        ):
            resp = auth_client.post(URL, {"text": AI_TEXT}, format="json")
        assert resp.status_code == 200

    @pytest.mark.django_db
    def test_trained_through_endpoint(self, auth_client, user):
        for i in range(10):
            make_scan(user, training_text(i), 10 + i * 7, 5 + i * 5)
        resp = auth_client.post(URL, {"text": AI_TEXT}, format="json")
        assert resp.status_code == 200, resp.data
        assert resp.data["model"] == "trained"
        assert isinstance(resp.data["percentile"], int)
        assert resp.data["training_scans"] == 10

    @pytest.mark.django_db
    def test_early_warning_through_endpoint(self, auth_client, monkeypatch):
        monkeypatch.setattr(pia, "similarity_heuristic", lambda f: 80.0)
        resp = auth_client.post(URL, {"text": AI_TEXT}, format="json")
        assert resp.status_code == 200
        assert resp.data["early_warning"] is True
        assert resp.data["warning_reasons"]

    def test_throttle_scope_is_pia(self):
        from plagiarism.pia_views import PredictIntegrityView
        assert PredictIntegrityView.throttle_scope == "pia"
