"""Admin console gating.

Two rules under test:
  * /api/metrics/ is platform-wide data (total scans across every user,
    active users, error rate) and must be 403 for a regular account.
  * the profile exposes a read-only `is_admin` flag so the frontend can
    route /dashboard to the system-monitoring view for staff only.
"""

import pytest
from django.contrib.auth import get_user_model

User = get_user_model()

pytestmark = pytest.mark.django_db


def test_metrics_forbidden_for_regular_user(auth_client):
    response = auth_client.get("/api/metrics/")
    assert response.status_code == 403


def test_metrics_forbidden_for_anonymous(api_client):
    response = api_client.get("/api/metrics/")
    assert response.status_code in (401, 403)


def test_metrics_allowed_for_staff(auth_client, user):
    user.is_staff = True
    user.save(update_fields=["is_staff"])

    response = auth_client.get("/api/metrics/")
    assert response.status_code == 200
    assert "total_scans" in response.data


def test_profile_reports_is_admin_false_for_regular_user(auth_client):
    response = auth_client.get("/api/auth/profile/")
    assert response.status_code == 200
    assert response.data["is_admin"] is False


def test_profile_reports_is_admin_true_for_staff(auth_client, user):
    user.is_staff = True
    user.save(update_fields=["is_staff"])

    response = auth_client.get("/api/auth/profile/")
    assert response.status_code == 200
    assert response.data["is_admin"] is True


def test_profile_reports_is_admin_true_for_superuser(auth_client, user):
    user.is_superuser = True
    user.save(update_fields=["is_superuser"])

    response = auth_client.get("/api/auth/profile/")
    assert response.status_code == 200
    assert response.data["is_admin"] is True


def test_is_admin_is_never_mass_assignable(auth_client, user):
    """PATCH must not let a user grant themselves admin."""
    response = auth_client.patch(
        "/api/auth/profile/", {"is_admin": True}, format="json"
    )
    assert response.status_code == 200
    assert response.data["is_admin"] is False

    user.refresh_from_db()
    assert user.is_staff is False
    assert user.is_superuser is False
