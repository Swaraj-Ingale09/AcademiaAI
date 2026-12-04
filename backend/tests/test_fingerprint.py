import pytest
from django.core.cache import cache
from services.fingerprint import DocumentFingerprinter


@pytest.fixture
def fingerprinter():
    return DocumentFingerprinter()


@pytest.mark.django_db
class TestFingerprintGeneratesSignature:
    def test_fingerprint_generates_signature(self, fingerprinter):
        text = "This is a sample document for fingerprinting purposes."
        result = fingerprinter.fingerprint(text)
        assert isinstance(result, list)
        assert len(result) == 128
        assert all(isinstance(x, int) for x in result)

    def test_fingerprint_empty_text(self, fingerprinter):
        result = fingerprinter.fingerprint("")
        assert result == []

    def test_fingerprint_whitespace_only(self, fingerprinter):
        result = fingerprinter.fingerprint("   ")
        assert result == []

    def test_fingerprint_short_text(self, fingerprinter):
        result = fingerprinter.fingerprint("hello")
        assert isinstance(result, list)
        assert len(result) == 128

    def test_fingerprint_deterministic(self, fingerprinter):
        text = "This is a deterministic test for fingerprinting."
        fp1 = fingerprinter.fingerprint(text)
        fp2 = fingerprinter.fingerprint(text)
        assert fp1 == fp2

    def test_fingerprint_different_texts_different_signatures(self, fingerprinter):
        text1 = "The cat sat on the mat and looked at the bird."
        text2 = "Quantum computing leverages superposition for parallel processing."
        fp1 = fingerprinter.fingerprint(text1)
        fp2 = fingerprinter.fingerprint(text2)
        assert fp1 != fp2


@pytest.mark.django_db
class TestIdenticalTextHighSimilarity:
    def test_identical_text_high_similarity(self, fingerprinter):
        text = "This is a comprehensive document about artificial intelligence."
        fp1 = fingerprinter.fingerprint(text)
        fp2 = fingerprinter.fingerprint(text)
        similarity = fingerprinter.compare(fp1, fp2)
        assert similarity == 1.0

    def test_similar_text_high_similarity(self, fingerprinter):
        text1 = "The quick brown fox jumps over the lazy dog near the river bank."
        text2 = "The quick brown fox jumps over the lazy dog near the river bank today."
        fp1 = fingerprinter.fingerprint(text1)
        fp2 = fingerprinter.fingerprint(text2)
        similarity = fingerprinter.compare(fp1, fp2)
        assert similarity > 0.3

    def test_compare_empty_fingerprints(self, fingerprinter):
        assert fingerprinter.compare([], []) == 0.0

    def test_compare_different_lengths(self, fingerprinter):
        fp1 = [1, 2, 3]
        fp2 = [1, 2]
        assert fingerprinter.compare(fp1, fp2) == 0.0


@pytest.mark.django_db
class TestDifferentTextLowSimilarity:
    def test_different_text_low_similarity(self, fingerprinter):
        text1 = "Machine learning algorithms process vast amounts of data efficiently."
        text2 = "The weather today is sunny with a chance of rain in the afternoon."
        fp1 = fingerprinter.fingerprint(text1)
        fp2 = fingerprinter.fingerprint(text2)
        similarity = fingerprinter.compare(fp1, fp2)
        assert similarity < 0.1

    def test_completely_unrelated_texts(self, fingerprinter):
        text1 = "Python is a versatile programming language used in web development."
        text2 = "Recipe for chocolate cake: mix flour, sugar, cocoa, and eggs."
        fp1 = fingerprinter.fingerprint(text1)
        fp2 = fingerprinter.fingerprint(text2)
        similarity = fingerprinter.compare(fp1, fp2)
        assert similarity < 0.1


@pytest.mark.django_db
class TestSelfPlagiarismDetection:
    def test_self_plagiarism_detection(self, fingerprinter, user):
        text = "This is a unique document about quantum computing applications."
        fp = fingerprinter.fingerprint(text)
        fingerprinter.store_fingerprint(1, fp, user.id)
        results = fingerprinter.check_self_plagiarism(text, user.id, threshold=0.3)
        assert len(results) > 0
        assert results[0]["similarity"] == 1.0

    def test_self_plagiarism_no_match(self, fingerprinter, user):
        text1 = "Machine learning algorithms process vast amounts of data efficiently."
        text2 = "The weather today is sunny with a chance of rain in the afternoon."
        fp1 = fingerprinter.fingerprint(text1)
        fingerprinter.store_fingerprint(1, fp1, user.id)
        results = fingerprinter.check_self_plagiarism(text2, user.id, threshold=0.5)
        assert len(results) == 0

    def test_self_plagiarism_no_stored_fingerprints(self, fingerprinter, user):
        text = "This is a test document."
        results = fingerprinter.check_self_plagiarism(text, user.id, threshold=0.3)
        assert results == []

    def test_find_similar(self, fingerprinter):
        text1 = "This is a comprehensive document about artificial intelligence."
        text2 = "This is a comprehensive document about machine learning."
        fp1 = fingerprinter.fingerprint(text1)
        fp2 = fingerprinter.fingerprint(text2)
        stored = {1: fp1}
        results = fingerprinter.find_similar(fp2, stored, threshold=0.1)
        assert len(results) > 0
        assert results[0]["scan_id"] == 1
        assert results[0]["similarity"] > 0

    def test_find_similar_no_matches(self, fingerprinter):
        text1 = "Machine learning algorithms process vast amounts of data efficiently."
        text2 = "The weather today is sunny with a chance of rain in the afternoon."
        fp1 = fingerprinter.fingerprint(text1)
        fp2 = fingerprinter.fingerprint(text2)
        stored = {1: fp1}
        results = fingerprinter.find_similar(fp2, stored, threshold=0.5)
        assert results == []

    def test_store_and_retrieve_fingerprint(self, fingerprinter, user):
        text = "Test document for storage."
        fp = fingerprinter.fingerprint(text)
        fingerprinter.store_fingerprint(42, fp, user.id)
        stored = fingerprinter._get_user_fingerprints(user.id)
        assert "42" in stored
        assert stored["42"] == fp
