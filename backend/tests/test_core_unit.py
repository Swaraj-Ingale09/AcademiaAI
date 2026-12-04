"""Unit tests for core utilities and models."""
import pytest
from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework import status

User = get_user_model()


@pytest.mark.django_db
class TestUserModel:
    """Test User model methods and properties."""

    def test_user_str(self, user):
        assert str(user) == "test@test.com"

    def test_storage_used_mb(self, user):
        user.storage_used = 1048576  # 1MB
        assert user.storage_used_mb == 1.0

    def test_storage_limit_mb(self, user):
        assert user.storage_limit_mb == 1024.0  # 1GB default

    def test_can_scan_within_limit(self, user):
        user.scans_this_month = 10
        user.scans_limit = 50
        assert user.can_scan is True

    def test_can_scan_at_limit(self, user):
        user.scans_this_month = 50
        user.scans_limit = 50
        assert user.can_scan is False

    def test_can_scan_premium_unlimited(self, user):
        user.scans_this_month = 1000
        user.scans_limit = 50
        user.is_premium = True
        assert user.can_scan is True

    def test_increment_scans_atomic(self, user):
        initial = user.scans_this_month
        user.increment_scans()
        user.refresh_from_db()
        assert user.scans_this_month == initial + 1

    def test_add_storage_atomic(self, user):
        initial = user.storage_used
        user.add_storage(1024)
        user.refresh_from_db()
        assert user.storage_used == initial + 1024

    def test_has_storage_available_free(self, user):
        user.is_premium = False
        user.storage_used = 500
        user.storage_limit = 1024
        assert user.has_storage_available is True

    def test_has_storage_available_exceeded(self, user):
        user.is_premium = False
        user.storage_used = 2048
        user.storage_limit = 1024
        assert user.has_storage_available is False

    def test_has_storage_available_premium(self, user):
        user.is_premium = True
        user.storage_used = 999999999
        assert user.has_storage_available is True


@pytest.mark.django_db
class TestHealthCheck:
    """Test health check endpoint."""

    def test_health_check_returns_200(self, api_client):
        response = api_client.get("/api/health/")
        assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
class TestLockoutNormalization:
    """Test lockout identifier normalization."""

    def test_normalize_email_lowercase(self):
        from accounts.lockout import _normalize_identifier
        assert _normalize_identifier("Test@Test.COM") == "test@test.com"

    def test_normalize_preserves_string(self):
        from accounts.lockout import _normalize_identifier
        assert _normalize_identifier("test@test.com") == "test@test.com"
