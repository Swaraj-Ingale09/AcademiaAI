"""Security tests for AcademiaAI."""
import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from django.core.cache import cache

User = get_user_model()


@pytest.mark.django_db
class TestSecurityHeaders:
    """Test security headers are present in responses."""

    def test_security_headers_present(self, api_client):
        response = api_client.get("/api/health/")
        assert "X-Content-Type-Options" in response
        assert response["X-Content-Type-Options"] == "nosniff"
        assert "X-Frame-Options" in response
        assert response["X-Frame-Options"] == "DENY"
        assert "X-XSS-Protection" in response
        assert "Referrer-Policy" in response

    def test_request_id_header(self, api_client):
        response = api_client.get("/api/health/")
        assert "X-Request-ID" in response
        assert "X-Response-Time" in response


@pytest.mark.django_db
class TestInputValidation:
    """Test input validation and sanitization."""

    def test_register_rejects_short_password(self, api_client):
        response = api_client.post("/api/auth/register/", {
            "email": "test@test.com",
            "username": "testuser",
            "password": "short",
            "password_confirm": "short",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_register_rejects_empty_email(self, api_client):
        response = api_client.post("/api/auth/register/", {
            "email": "",
            "username": "testuser",
            "password": "securepass123",
            "password_confirm": "securepass123",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_plagiarism_check_rejects_empty_text(self, auth_client):
        response = auth_client.post("/api/plagiarism/check/", {"text": ""})
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_plagiarism_check_rejects_no_text_or_file(self, auth_client):
        response = auth_client.post("/api/plagiarism/check/", {})
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_grammar_check_rejects_short_text(self, auth_client):
        response = auth_client.post("/api/plagiarism/grammar/", {
            "text": "Hi",
            "mode": "standard",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_paraphrase_rejects_empty_text(self, auth_client):
        response = auth_client.post("/api/plagiarism/paraphrase/", {
            "text": "",
            "mode": "standard",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_citation_create_requires_doi_or_title(self, auth_client):
        response = auth_client.post("/api/documents/citations/create/", {})
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestRateLimiting:
    """Test rate limiting configuration."""

    def test_auth_rate_limit_configured(self):
        # Read rates from the settings module directly — the autouse
        # disable_throttling fixture empties settings.REST_FRAMEWORK during tests.
        from config.settings import base as base_settings

        throttle_rates = base_settings.REST_FRAMEWORK.get("DEFAULT_THROTTLE_RATES", {})
        assert "auth" in throttle_rates
        assert "plagiarism_check" in throttle_rates
        assert "paraphrase" in throttle_rates
        assert "grammar_check" in throttle_rates


@pytest.mark.django_db
class TestAuthentication:
    """Test authentication enforcement."""

    def test_protected_endpoints_require_auth(self, api_client):
        endpoints = [
            "/api/auth/profile/",
            "/api/auth/stats/",
            "/api/plagiarism/check/",
            "/api/plagiarism/history/",
            "/api/documents/",
            "/api/documents/citations/",
        ]
        for endpoint in endpoints:
            response = api_client.get(endpoint)
            assert response.status_code == status.HTTP_401_UNAUTHORIZED, f"{endpoint} should require auth"

    def test_public_endpoints_accessible(self, api_client):
        response = api_client.get("/api/health/")
        assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
class TestAccountLockoutSecurity:
    """Test lockout bypass prevention."""

    def test_lockout_case_insensitive(self, api_client, user):
        """Lockout should work regardless of email case."""
        cache.clear()
        for i in range(5):
            api_client.post("/api/auth/login/", {
                "email": "TEST@TEST.COM",
                "password": "wrongpass",
            })

        response = api_client.post("/api/auth/login/", {
            "email": "test@test.com",
            "password": "wrongpass",
        })
        assert response.status_code == status.HTTP_423_LOCKED

    def test_lockout_different_cases_same_account(self, api_client, user):
        """Different email cases should count towards same lockout."""
        cache.clear()
        for i in range(3):
            api_client.post("/api/auth/login/", {
                "email": "Test@Test.com",
                "password": "wrongpass",
            })

        response = api_client.post("/api/auth/login/", {
            "email": "test@test.com",
            "password": "wrongpass",
        })
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.data.get("locked_out") is not True
        # 3 case-variant attempts + this one = 4 total → 1 attempt remaining.
        # If case-variant attempts were NOT counted, remaining would be 4.
        assert "1 attempt(s) remaining" in response.data.get("message", "")


@pytest.mark.django_db
class TestPasswordSecurity:
    """Test password-related security."""

    def test_password_not_returned_in_profile(self, auth_client):
        response = auth_client.get("/api/auth/profile/")
        assert "password" not in response.data

    def test_change_password_requires_old_password(self, auth_client):
        response = auth_client.post("/api/auth/change-password/", {
            "new_password": "newsecurepass123",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_change_password_minimum_length(self, auth_client):
        response = auth_client.post("/api/auth/change-password/", {
            "old_password": "testpass123",
            "new_password": "short",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestErrorHandling:
    """Test error response format consistency."""

    def test_404_has_consistent_format(self, api_client, auth_client):
        response = auth_client.get("/api/plagiarism/99999/")
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "error" in response.data or "detail" in response.data

    def test_405_method_not_allowed(self, api_client):
        response = api_client.put("/api/auth/register/", {})
        assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED


@pytest.mark.django_db
class TestEmailVerificationEnforcement:
    """Unverified accounts must not reach costly AI endpoints."""

    def _make_unverified_client(self, api_client, db):
        unverified = User.objects.create_user(
            email="unverified@test.com",
            username="unverified",
            password="testpass123",
            email_verified=False,
        )
        api_client.force_authenticate(user=unverified)
        return api_client

    def test_scan_blocked_until_verified(self, api_client, db):
        client = self._make_unverified_client(api_client, db)
        response = client.post("/api/plagiarism/check/", {"text": "some text to scan"})
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert "verify" in str(response.data).lower()

    def test_ai_detect_blocked_until_verified(self, api_client, db):
        client = self._make_unverified_client(api_client, db)
        response = client.post(
            "/api/plagiarism/ai-detect/",
            {"text": " ".join(["word"] * 30)},
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_paraphrase_blocked_until_verified(self, api_client, db):
        client = self._make_unverified_client(api_client, db)
        response = client.post(
            "/api/plagiarism/paraphrase/",
            {"text": "some text to paraphrase", "mode": "standard"},
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_verified_user_can_reach_endpoints(self, auth_client):
        """Fixture users are verified — scan validation errors (not 403) prove the gate is open."""
        response = auth_client.post("/api/plagiarism/check/", {"text": ""})
        assert response.status_code == status.HTTP_400_BAD_REQUEST
