import pytest
from unittest.mock import patch, MagicMock
from rest_framework import status
from django.core.cache import cache

from plagiarism.models import PlagiarismScan, PlagiarismMatch, AIScanResult


@pytest.mark.django_db
class TestPlagiarismCheckRequiresAuth:
    def test_plagiarism_check_requires_auth(self, api_client):
        response = api_client.post("/api/plagiarism/check/", {"text": "test"})
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_plagiarism_status_requires_auth(self, api_client):
        response = api_client.get("/api/plagiarism/status/1/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_plagiarism_history_requires_auth(self, api_client):
        response = api_client.get("/api/plagiarism/history/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestPlagiarismCheckRequiresTextOrFile:
    def test_plagiarism_check_requires_text_or_file(self, auth_client):
        response = auth_client.post("/api/plagiarism/check/", {})
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_plagiarism_check_empty_text(self, auth_client):
        response = auth_client.post("/api/plagiarism/check/", {"text": ""})
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_plagiarism_check_whitespace_only(self, auth_client):
        response = auth_client.post("/api/plagiarism/check/", {"text": "   "})
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestPlagiarismCheckTextScan:
    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_plagiarism_check_text_scan_returns_202(self, mock_delay, auth_client):
        mock_delay.return_value = MagicMock(id=1)
        response = auth_client.post("/api/plagiarism/check/", {
            "text": "This is a sample text for plagiarism checking that is long enough."
        })
        assert response.status_code == status.HTTP_202_ACCEPTED
        assert "scan_id" in response.data
        assert response.data["status"] == "pending"

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_plagiarism_check_text_scan_creates_scan(self, mock_delay, auth_client, user):
        mock_delay.return_value = MagicMock(id=1)
        auth_client.post("/api/plagiarism/check/", {
            "text": "This is a sample text for plagiarism checking that is long enough."
        })
        assert PlagiarismScan.objects.filter(user=user).exists()

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_plagiarism_check_text_scan_with_document_name(self, mock_delay, auth_client):
        mock_delay.return_value = MagicMock(id=1)
        response = auth_client.post("/api/plagiarism/check/", {
            "text": "This is a sample text for plagiarism checking that is long enough.",
            "document_name": "My Essay",
        })
        assert response.status_code == status.HTTP_202_ACCEPTED
        scan = PlagiarismScan.objects.get(id=response.data["scan_id"])
        assert scan.document_name == "My Essay"

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_plagiarism_check_text_too_long(self, mock_delay, auth_client):
        long_text = "word " * 500001
        response = auth_client.post("/api/plagiarism/check/", {"text": long_text})
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_plagiarism_check_increments_scan_count(self, mock_delay, auth_client, user):
        mock_delay.return_value = MagicMock(id=1)
        initial_count = user.scans_this_month
        auth_client.post("/api/plagiarism/check/", {
            "text": "This is a sample text for plagiarism checking that is long enough."
        })
        user.refresh_from_db()
        assert user.scans_this_month == initial_count + 1


@pytest.mark.django_db
class TestScanStatusPending:
    def test_scan_status_pending(self, auth_client, user):
        scan = PlagiarismScan.objects.create(
            user=user,
            document_name="Test Doc",
            original_text="test",
            status="pending",
        )
        response = auth_client.get(f"/api/plagiarism/status/{scan.id}/")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == "pending"
        assert response.data["id"] == scan.id


@pytest.mark.django_db
class TestScanStatusCompleted:
    def test_scan_status_completed(self, auth_client, user):
        scan = PlagiarismScan.objects.create(
            user=user,
            document_name="Test Doc",
            original_text="test",
            status="completed",
            overall_score=25.5,
            ai_generated_score=10.0,
            word_count=2,
            sources_searched=5,
            scan_duration_ms=1500,
        )
        AIScanResult.objects.create(
            scan=scan,
            overall_score=10.0,
            confidence=0.85,
            metrics={"word_count": 2},
        )
        response = auth_client.get(f"/api/plagiarism/status/{scan.id}/")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == "completed"
        assert response.data["overall_score"] == 25.5
        assert response.data["ai_generated_score"] == 10.0
        assert response.data["ai_result"] is not None
        assert response.data["ai_result"]["overall_score"] == 10.0


@pytest.mark.django_db
class TestScanStatusNotFound:
    def test_scan_status_not_found(self, auth_client):
        response = auth_client.get("/api/plagiarism/status/99999/")
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "error" in response.data

    def test_scan_status_other_users_scan(self, auth_client, second_user):
        scan = PlagiarismScan.objects.create(
            user=second_user,
            document_name="Other User Doc",
            original_text="test",
            status="completed",
        )
        response = auth_client.get(f"/api/plagiarism/status/{scan.id}/")
        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestScanLimitEnforced:
    def test_scan_limit_enforced(self, limit_reached_client):
        response = limit_reached_client.post("/api/plagiarism/check/", {
            "text": "This is a sample text for plagiarism checking that is long enough."
        })
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert "limit" in response.data["error"].lower()

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_premium_user_no_limit(self, mock_delay, premium_client, premium_user):
        mock_delay.return_value = MagicMock(id=1)
        premium_user.scans_this_month = 1000
        premium_user.save()
        response = premium_client.post("/api/plagiarism/check/", {
            "text": "This is a sample text for plagiarism checking that is long enough."
        })
        assert response.status_code == status.HTTP_202_ACCEPTED


@pytest.mark.django_db
class TestUnsupportedFileFormat:
    def test_unsupported_file_format(self, auth_client):
        from django.core.files.uploadedfile import SimpleUploadedFile
        file = SimpleUploadedFile("test.exe", b"binary content", content_type="application/octet-stream")
        response = auth_client.post("/api/plagiarism/check/", {"file": file})
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "unsupported" in response.data["error"].lower() or "format" in response.data["error"].lower()


@pytest.mark.django_db
class TestFileUploadSizeLimit:
    def test_file_upload_size_limit(self, auth_client):
        from django.core.files.uploadedfile import SimpleUploadedFile
        large_content = b"x" * (21 * 1024 * 1024)
        file = SimpleUploadedFile("large.txt", large_content, content_type="text/plain")
        response = auth_client.post("/api/plagiarism/check/", {"file": file})
        assert response.status_code == status.HTTP_413_REQUEST_ENTITY_TOO_LARGE


@pytest.mark.django_db
class TestPlagiarismHistory:
    def test_plagiarism_history_empty(self, auth_client):
        response = auth_client.get("/api/plagiarism/history/")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["results"] == []

    def test_plagiarism_history_returns_user_scans(self, auth_client, user):
        PlagiarismScan.objects.create(
            user=user, document_name="Doc 1", original_text="test", status="completed"
        )
        response = auth_client.get("/api/plagiarism/history/")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["count"] == 1
        assert len(response.data["results"]) == 1


@pytest.mark.django_db
class TestPlagiarismDetail:
    def test_plagiarism_detail(self, auth_client, user):
        scan = PlagiarismScan.objects.create(
            user=user, document_name="Doc 1", original_text="test", status="completed"
        )
        response = auth_client.get(f"/api/plagiarism/{scan.id}/")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["document_name"] == "Doc 1"
