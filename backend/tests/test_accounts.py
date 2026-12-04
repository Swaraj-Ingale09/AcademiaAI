import pytest
from unittest.mock import patch, MagicMock
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken
from datetime import timedelta

from accounts.verification import (
    generate_verification_token,
    verify_token,
)
from accounts.models import PasswordResetToken

User = get_user_model()


@pytest.mark.django_db
class TestRegisterUser:
    def test_register_user(self, api_client):
        response = api_client.post("/api/auth/register/", {
            "email": "newuser@test.com",
            "username": "newuser",
            "password": "securepass123",
            "password_confirm": "securepass123",
            "university": "MIT",
            "role": "student",
        })
        assert response.status_code == status.HTTP_201_CREATED
        assert "tokens" in response.data
        assert "user" in response.data
        assert response.data["user"]["email"] == "newuser@test.com"
        assert response.data["user"]["username"] == "newuser"
        assert User.objects.filter(email="newuser@test.com").exists()

    def test_register_returns_tokens(self, api_client):
        response = api_client.post("/api/auth/register/", {
            "email": "newuser@test.com",
            "username": "newuser",
            "password": "securepass123",
            "password_confirm": "securepass123",
        })
        assert response.status_code == status.HTTP_201_CREATED
        assert "access" in response.data["tokens"]
        assert "refresh" in response.data["tokens"]

    def test_register_password_mismatch(self, api_client):
        response = api_client.post("/api/auth/register/", {
            "email": "newuser@test.com",
            "username": "newuser",
            "password": "securepass123",
            "password_confirm": "differentpass",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_register_short_password(self, api_client):
        response = api_client.post("/api/auth/register/", {
            "email": "newuser@test.com",
            "username": "newuser",
            "password": "short",
            "password_confirm": "short",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestRegisterDuplicateEmail:
    def test_register_duplicate_email(self, api_client, user):
        response = api_client.post("/api/auth/register/", {
            "email": "test@test.com",
            "username": "another",
            "password": "securepass123",
            "password_confirm": "securepass123",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestLoginSuccess:
    def test_login_success(self, api_client, user):
        response = api_client.post("/api/auth/login/", {
            "email": "test@test.com",
            "password": "testpass123",
        })
        assert response.status_code == status.HTTP_200_OK
        assert "access" in response.data
        assert "refresh" in response.data

    def test_login_returns_valid_token(self, api_client, user):
        response = api_client.post("/api/auth/login/", {
            "email": "test@test.com",
            "password": "testpass123",
        })
        assert response.status_code == status.HTTP_200_OK
        access_token = response.data["access"]
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        profile_response = api_client.get("/api/auth/profile/")
        assert profile_response.status_code == status.HTTP_200_OK
        assert profile_response.data["email"] == "test@test.com"

    def test_login_nonexistent_user(self, api_client):
        response = api_client.post("/api/auth/login/", {
            "email": "nonexistent@test.com",
            "password": "anypass",
        })
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestLoginWrongPassword:
    def test_login_wrong_password(self, api_client, user):
        response = api_client.post("/api/auth/login/", {
            "email": "test@test.com",
            "password": "wrongpass",
        })
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert "remaining" in response.data["message"].lower()

    def test_login_lockout_after_5_attempts(self, api_client, user):
        cache.clear()
        for i in range(5):
            api_client.post("/api/auth/login/", {
                "email": "test@test.com",
                "password": "wrongpass",
            })
        response = api_client.post("/api/auth/login/", {
            "email": "test@test.com",
            "password": "wrongpass",
        })
        assert response.status_code == status.HTTP_423_LOCKED
        assert response.data["locked_out"] is True

    def test_lockout_resets_on_correct_password(self, api_client, user):
        cache.clear()
        for i in range(4):
            api_client.post("/api/auth/login/", {
                "email": "test@test.com",
                "password": "wrongpass",
            })
        response = api_client.post("/api/auth/login/", {
            "email": "test@test.com",
            "password": "testpass123",
        })
        assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
class TestTokenRefresh:
    def test_token_refresh(self, api_client, user_tokens):
        response = api_client.post("/api/auth/token/refresh/", {
            "refresh": user_tokens["refresh"],
        })
        assert response.status_code == status.HTTP_200_OK
        assert "access" in response.data

    def test_token_refresh_invalid_token(self, api_client):
        response = api_client.post("/api/auth/token/refresh/", {
            "refresh": "invalidtoken",
        })
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_token_refresh_expired_token(self, api_client, user):
        refresh = RefreshToken.for_user(user)
        refresh.set_exp(lifetime=timedelta(seconds=-1))
        response = api_client.post("/api/auth/token/refresh/", {
            "refresh": str(refresh),
        })
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestChangePassword:
    def test_change_password(self, auth_client, user):
        response = auth_client.post("/api/auth/change-password/", {
            "old_password": "testpass123",
            "new_password": "newsecurepass123",
        })
        assert response.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        assert user.check_password("newsecurepass123")
        assert not user.check_password("testpass123")

    def test_change_password_wrong_old(self, auth_client):
        response = auth_client.post("/api/auth/change-password/", {
            "old_password": "wrongold",
            "new_password": "newsecurepass123",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_change_password_same_password(self, auth_client):
        response = auth_client.post("/api/auth/change-password/", {
            "old_password": "testpass123",
            "new_password": "testpass123",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_change_password_too_short(self, auth_client):
        response = auth_client.post("/api/auth/change-password/", {
            "old_password": "testpass123",
            "new_password": "short",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_change_password_requires_auth(self, api_client):
        response = api_client.post("/api/auth/change-password/", {
            "old_password": "testpass123",
            "new_password": "newsecurepass123",
        })
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestSendVerificationEmail:
    @patch("accounts.views.send_verification_email")
    def test_send_verification_email(self, mock_send, auth_client, user):
        mock_send.return_value = "token123"
        user.email_verified = False
        user.save()
        response = auth_client.post("/api/auth/send-verification/", {
            "email": user.email,
        })
        assert response.status_code == status.HTTP_200_OK
        mock_send.assert_called_once_with(user)

    def test_send_verification_nonexistent_email(self, api_client):
        response = api_client.post("/api/auth/send-verification/", {
            "email": "nonexistent@test.com",
        })
        assert response.status_code == status.HTTP_200_OK

    def test_send_verification_already_verified(self, api_client, user):
        user.email_verified = True
        user.save()
        response = api_client.post("/api/auth/send-verification/", {
            "email": user.email,
        })
        assert response.status_code == status.HTTP_200_OK
        assert "already verified" in response.data["message"].lower()

    def test_send_verification_requires_email(self, api_client):
        response = api_client.post("/api/auth/send-verification/", {})
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestVerifyEmailValidToken:
    @patch("accounts.views.audit_logger")
    def test_verify_email_valid_token(self, mock_audit, api_client, user):
        user.email_verified = False
        user.save()
        token = generate_verification_token(user.id)
        response = api_client.post("/api/auth/verify-email/", {"token": token})
        assert response.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        assert user.email_verified is True
        assert user.email_verified_at is not None

    def test_verify_email_already_verified(self, api_client, user):
        user.email_verified = True
        user.save()
        token = generate_verification_token(user.id)
        response = api_client.post("/api/auth/verify-email/", {"token": token})
        assert response.status_code == status.HTTP_200_OK
        assert "already verified" in response.data["message"].lower()

    def test_verify_email_requires_token(self, api_client):
        response = api_client.post("/api/auth/verify-email/", {})
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestVerifyEmailExpiredToken:
    def test_verify_email_expired_token(self, api_client, user):
        token = generate_verification_token(user.id)
        with patch("accounts.views.verify_token", return_value=None):
            response = api_client.post("/api/auth/verify-email/", {"token": token})
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "invalid" in response.data["error"].lower() or "expired" in response.data["error"].lower()

    def test_verify_email_invalid_token(self, api_client):
        response = api_client.post("/api/auth/verify-email/", {"token": "invalidtoken"})
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestSendPasswordReset:
    @patch("accounts.views.EmailMultiAlternatives")
    def test_send_password_reset(self, mock_email, api_client, user):
        response = api_client.post("/api/auth/send-reset/", {"email": user.email})
        assert response.status_code == status.HTTP_200_OK
        assert PasswordResetToken.objects.filter(user=user, is_used=False).exists()

    def test_send_password_reset_nonexistent_email(self, api_client):
        response = api_client.post("/api/auth/send-reset/", {
            "email": "nonexistent@test.com",
        })
        assert response.status_code == status.HTTP_200_OK

    def test_send_password_reset_requires_email(self, api_client):
        response = api_client.post("/api/auth/send-reset/", {})
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestResetPasswordCodeFlow:
    """End-to-end 6-digit code reset flow: send-reset → verify-reset-code → complete-reset."""

    @patch("accounts.views.EmailMultiAlternatives")
    def test_reset_password_full_flow(self, mock_email, api_client, user):
        response = api_client.post("/api/auth/send-reset/", {"email": user.email})
        assert response.status_code == status.HTTP_200_OK

        reset = PasswordResetToken.objects.get(user=user, is_used=False)

        response = api_client.post("/api/auth/verify-reset-code/", {
            "email": user.email,
            "token": reset.token,
        })
        assert response.status_code == status.HTTP_200_OK

        response = api_client.post("/api/auth/complete-reset/", {
            "email": user.email,
            "token": reset.token,
            "new_password": "resetpass123",
        })
        assert response.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        assert user.check_password("resetpass123")

        reset.refresh_from_db()
        assert reset.is_used is True

    def test_reset_password_invalid_code(self, api_client, user):
        response = api_client.post("/api/auth/complete-reset/", {
            "email": user.email,
            "token": "000000",
            "new_password": "resetpass123",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_reset_password_expired_code(self, api_client, user):
        PasswordResetToken.objects.create(
            user=user,
            email=user.email,
            token="123456",
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        response = api_client.post("/api/auth/complete-reset/", {
            "email": user.email,
            "token": "123456",
            "new_password": "resetpass123",
        })
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_reset_password_too_short(self, api_client, user):
        response = api_client.post("/api/auth/complete-reset/", {
            "email": user.email,
            "token": "123456",
            "new_password": "short",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_reset_password_requires_fields(self, api_client):
        response = api_client.post("/api/auth/complete-reset/", {})
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestProfile:
    def test_get_profile(self, auth_client):
        response = auth_client.get("/api/auth/profile/")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["email"] == "test@test.com"

    def test_update_profile(self, auth_client):
        response = auth_client.patch("/api/auth/profile/", {"university": "Stanford"})
        assert response.status_code == status.HTTP_200_OK
        assert response.data["university"] == "Stanford"


@pytest.mark.django_db
class TestUserStats:
    def test_user_stats(self, auth_client):
        response = auth_client.get("/api/auth/stats/")
        assert response.status_code == status.HTTP_200_OK
        assert "total_scans" in response.data
        assert "scans_limit" in response.data
        assert "email_verified" in response.data
        assert "storage_used_mb" in response.data
        assert "is_premium" in response.data
