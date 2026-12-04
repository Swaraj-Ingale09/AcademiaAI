import pytest
from unittest.mock import patch, MagicMock
from rest_framework import status

from ml.ai_detector import AIDetector


@pytest.mark.django_db
class TestAIDetectRequiresAuth:
    def test_ai_detect_requires_auth(self, api_client):
        response = api_client.post("/api/plagiarism/ai-detect/", {"text": "test"})
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestAIDetectShortText:
    def test_ai_detect_short_text(self, auth_client):
        response = auth_client.post("/api/plagiarism/ai-detect/", {
            "text": "Short text"
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "20 words" in response.data["error"]

    def test_ai_detect_exactly_20_words(self, auth_client):
        text = " ".join(["word"] * 20)
        response = auth_client.post("/api/plagiarism/ai-detect/", {"text": text})
        assert response.status_code == status.HTTP_200_OK

    def test_ai_detect_19_words(self, auth_client):
        text = " ".join(["word"] * 19)
        response = auth_client.post("/api/plagiarism/ai-detect/", {"text": text})
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_ai_detect_empty_text(self, auth_client):
        response = auth_client.post("/api/plagiarism/ai-detect/", {"text": ""})
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_ai_detect_no_text_field(self, auth_client):
        response = auth_client.post("/api/plagiarism/ai-detect/", {})
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestAIDetectReturnsMetrics:
    def test_ai_detect_returns_metrics(self, auth_client):
        text = " ".join(["The comprehensive analysis demonstrates significant findings."] * 10)
        response = auth_client.post("/api/plagiarism/ai-detect/", {"text": text})
        assert response.status_code == status.HTTP_200_OK
        assert "overall_score" in response.data
        assert "confidence" in response.data
        assert "is_ai" in response.data
        assert "verdict" in response.data
        assert "paragraph_scores" in response.data
        assert "sentence_scores" in response.data
        assert "metrics" in response.data

    def test_ai_detect_metrics_has_required_keys(self, auth_client):
        text = " ".join(["The comprehensive analysis demonstrates significant findings."] * 10)
        response = auth_client.post("/api/plagiarism/ai-detect/", {"text": text})
        metrics = response.data["metrics"]
        expected_keys = [
            "word_count", "sentence_count", "vocab_richness", "avg_word_length",
            "avg_sentence_length", "sentence_length_variance", "burstiness",
            "transition_entropy", "punctuation_ratio", "ai_phrase_count",
            "ai_phrase_density", "type_token_ratio", "hapax_legomena_ratio",
            "yule_k_measure", "avg_sentence_complexity", "passive_voice_ratio",
            "repeated_starters", "formality_score", "connective_density",
            "paragraph_uniformity", "vocabulary_diversity", "sentence_rhythm",
            "redundancy_score",
        ]
        for key in expected_keys:
            assert key in metrics, f"Missing metric: {key}"

    def test_ai_detect_verdict_matches_is_ai(self, auth_client):
        text = " ".join(["The comprehensive analysis demonstrates significant findings."] * 10)
        response = auth_client.post("/api/plagiarism/ai-detect/", {"text": text})
        assert response.data["verdict"] in ["AI-Generated", "Human-Written"]
        if response.data["is_ai"]:
            assert response.data["verdict"] == "AI-Generated"
        else:
            assert response.data["verdict"] == "Human-Written"


@pytest.mark.django_db
class TestAIDetectHumanText:
    def test_ai_detect_human_text(self, auth_client, human_text):
        response = auth_client.post("/api/plagiarism/ai-detect/", {"text": human_text})
        assert response.status_code == status.HTTP_200_OK
        assert response.data["overall_score"] < 50.0
        assert not response.data["is_ai"]

    def test_ai_detect_informal_text(self, auth_client):
        informal_text = (
            "hey so i was thinking maybe we could grab lunch tomorrow? "
            "ive been craving pizza all week lol. also did you see that "
            "movie last night it was pretty wild honestly not sure what "
            "to think about the ending tho. anyway let me know what u think"
        )
        response = auth_client.post("/api/plagiarism/ai-detect/", {"text": informal_text})
        assert response.status_code == status.HTTP_200_OK
        assert response.data["overall_score"] < 40.0


@pytest.mark.django_db
class TestAIDetectStructuredText:
    def test_ai_detect_structured_text(self, auth_client):
        structured_text = (
            "Furthermore, the comprehensive analysis demonstrates significant findings "
            "in the realm of artificial intelligence. Moreover, the methodology employed "
            "in this study leverages cutting-edge techniques to shed light on the "
            "multifaceted landscape of modern research. It is important to note that "
            "numerous studies have emerged as pivotal in this regard. Consequently, the "
            "results indicate a paradigm shift in our understanding of the subject matter. "
            "In conclusion, this paper aims to facilitate a holistic approach to the "
            "implementation of scalable frameworks. Additionally, the integration of "
            "these methodologies necessitates a robust framework for optimization. "
            "Subsequently, the utilization of innovative strategies has become increasingly "
            "paramount in the contemporary landscape."
        )
        response = auth_client.post("/api/plagiarism/ai-detect/", {"text": structured_text})
        assert response.status_code == status.HTTP_200_OK
        assert response.data["overall_score"] > 30.0

    def test_ai_detect_paragraph_scores_are_list(self, auth_client):
        text = " ".join(["The comprehensive analysis demonstrates significant findings."] * 10)
        response = auth_client.post("/api/plagiarism/ai-detect/", {"text": text})
        assert isinstance(response.data["paragraph_scores"], list)
        assert len(response.data["paragraph_scores"]) > 0

    def test_ai_detect_sentence_scores_are_list(self, auth_client):
        text = " ".join(["The comprehensive analysis demonstrates significant findings."] * 10)
        response = auth_client.post("/api/plagiarism/ai-detect/", {"text": text})
        assert isinstance(response.data["sentence_scores"], list)
        assert len(response.data["sentence_scores"]) > 0


@pytest.mark.django_db
class TestAIDetectorUnit:
    def test_detector_empty_text(self):
        detector = AIDetector()
        result = detector.detect("")
        assert result["is_ai"] is False
        assert result["overall_score"] == 0.0
        assert result["confidence"] == 0.0

    def test_detector_short_text(self):
        detector = AIDetector()
        result = detector.detect("too short")
        assert result["is_ai"] is False
        assert result["overall_score"] == 0.0

    def test_detector_returns_all_fields(self):
        detector = AIDetector()
        text = " ".join(["The comprehensive analysis demonstrates significant findings."] * 10)
        result = detector.detect(text)
        assert "is_ai" in result
        assert "confidence" in result
        assert "overall_score" in result
        assert "paragraph_scores" in result
        assert "sentence_scores" in result
        assert "metrics" in result

    def test_detector_score_range(self):
        detector = AIDetector()
        text = " ".join(["The comprehensive analysis demonstrates significant findings."] * 10)
        result = detector.detect(text)
        assert 0 <= result["overall_score"] <= 100
        assert 0 <= result["confidence"] <= 1
