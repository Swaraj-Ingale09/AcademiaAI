"""Dashboard APIs: personal activity feed + admin console.

The split under test:
  * /api/auth/activity/  — merged, lean feed of a user's own work only.
  * /api/admin/*         — platform-wide data, staff-only (403 otherwise).
"""

import pytest
from rest_framework.test import APIRequestFactory

from core.audit import AuditLog, log_action
from documents.models import Document
from plagiarism.models import GrammarCheck, PlagiarismScan, RewriteHistory

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff_client(api_client, user):
    user.is_staff = True
    user.save(update_fields=["is_staff"])
    api_client.force_authenticate(user=user)
    return api_client


def make_scan(user, **kw):
    kw.setdefault("document_name", "Thesis draft")
    kw.setdefault("original_text", "body text")
    return PlagiarismScan.objects.create(user=user, **kw)


ADMIN_ENDPOINTS = [
    "/api/admin/overview/",
    "/api/admin/users/",
    "/api/admin/feature-usage/",
    "/api/admin/activity/",
    "/api/admin/actions/",
]


# ─── Personal activity feed ──────────────────────────────────────────────────


def test_activity_requires_auth(api_client):
    assert api_client.get("/api/auth/activity/").status_code in (401, 403)


def test_activity_merges_own_features(auth_client, user):
    make_scan(user, overall_score=12.5, word_count=100)
    RewriteHistory.objects.create(
        user=user, original_text="a", rewritten_text="b", mode="academic"
    )
    GrammarCheck.objects.create(user=user, text="t", score=88.0, issue_count=3)
    Document.objects.create(user=user, title="Lab report", doc_type="essay", content={})

    response = auth_client.get("/api/auth/activity/")
    assert response.status_code == 200
    results = response.data["results"]

    assert {i["kind"] for i in results} == {"scan", "paraphrase", "grammar", "document"}
    scan = next(i for i in results if i["kind"] == "scan")
    assert scan["title"] == "Thesis draft"
    assert scan["score"] == 12.5
    assert scan["detail"]["matches_count"] == 0
    assert all(i["created_at"] for i in results)


def test_activity_never_leaks_other_users(auth_client, second_user):
    make_scan(second_user, document_name="Someone else's work")
    RewriteHistory.objects.create(
        user=second_user, original_text="a", rewritten_text="b", mode="standard"
    )

    response = auth_client.get("/api/auth/activity/")
    assert response.status_code == 200
    assert response.data["results"] == []


def test_activity_humanize_kind(auth_client, user):
    RewriteHistory.objects.create(
        user=user, original_text="a", rewritten_text="b", mode="humanize"
    )
    response = auth_client.get("/api/auth/activity/")
    assert response.data["results"][0]["kind"] == "humanize"


def test_activity_is_lean_no_text_bodies(auth_client, user):
    """The feed exists to render rows — full text bodies must not ride along."""
    make_scan(user)
    RewriteHistory.objects.create(
        user=user,
        original_text="O" * 5000,
        rewritten_text="R" * 5000,
        mode="standard",
    )
    response = auth_client.get("/api/auth/activity/")
    for item in response.data["results"]:
        assert "original_text" not in item
        assert "rewritten_text" not in item
        assert "text" not in item


# ─── Admin gating ────────────────────────────────────────────────────────────


def test_admin_endpoints_forbidden_for_regular_user(auth_client):
    for url in ADMIN_ENDPOINTS:
        assert auth_client.get(url).status_code == 403, url


def test_admin_endpoints_forbidden_for_anonymous(api_client):
    for url in ADMIN_ENDPOINTS:
        assert api_client.get(url).status_code in (401, 403), url


# ─── Admin overview ──────────────────────────────────────────────────────────


def test_overview_shape_and_counts(staff_client, user):
    make_scan(user, status="completed")
    make_scan(user, status="failed")

    response = staff_client.get("/api/admin/overview/")
    assert response.status_code == 200
    data = response.data

    assert data["users"]["total"] == 1
    assert data["users"]["verified"] == 1
    assert data["scans"]["total"] == 2
    assert data["scans"]["completed"] == 1
    assert data["scans"]["failed"] == 1
    assert data["scans"]["success_rate_percent"] == 50.0
    assert "by_role" in data["users"]
    assert "error_rate_percent" in data["activity"]
    assert data["period"] == "30_days"


# ─── Admin roster ────────────────────────────────────────────────────────────


def test_users_list_includes_everyone(staff_client, user, second_user):
    response = staff_client.get("/api/admin/users/")
    assert response.status_code == 200
    emails = [u["email"] for u in response.data["results"]]
    assert set(emails) == {"test@test.com", "second@test.com"}


def test_users_list_search(staff_client, second_user):
    response = staff_client.get("/api/admin/users/?search=second")
    emails = [u["email"] for u in response.data["results"]]
    assert emails == ["second@test.com"]


def test_users_list_carries_usage_and_status(staff_client, user):
    make_scan(user)
    response = staff_client.get("/api/admin/users/")
    row = response.data["results"][0]
    assert row["total_scans"] == 1
    assert row["status"] == "active"  # fixture user is verified + active
    assert "storage_used_mb" in row
    assert "last_login" in row


def test_users_list_marks_unverified(staff_client, user):
    user.email_verified = False
    user.save(update_fields=["email_verified"])
    response = staff_client.get("/api/admin/users/")
    assert response.data["results"][0]["status"] == "unverified"


# ─── Admin feature usage ─────────────────────────────────────────────────────


def test_feature_usage_totals_and_series(staff_client, user):
    RewriteHistory.objects.create(
        user=user, original_text="a", rewritten_text="b", mode="humanize"
    )
    RewriteHistory.objects.create(
        user=user, original_text="a", rewritten_text="b", mode="academic"
    )
    GrammarCheck.objects.create(user=user, text="t", score=90.0)
    make_scan(user)

    response = staff_client.get("/api/admin/feature-usage/")
    assert response.status_code == 200
    totals = response.data["totals"]
    assert totals["humanizes"] == 1
    assert totals["paraphrases"] == 1
    assert totals["grammar_checks"] == 1
    assert totals["scans"] == 1
    assert len(response.data["daily"]) == 30
    assert response.data["daily"][-1]["date"]  # zero-filled, dated


# ─── Admin activity stream ───────────────────────────────────────────────────


def test_activity_stream_carries_ip_and_user(staff_client, user):
    request = APIRequestFactory().get("/")
    request.META["REMOTE_ADDR"] = "203.0.113.9"
    log_action(user=user, action="scan_started", request=request)
    log_action(user=user, action="login", request=None)

    response = staff_client.get("/api/admin/activity/")
    assert response.status_code == 200
    results = response.data["results"]
    assert any(r["ip_address"] == "203.0.113.9" for r in results)
    assert any(r["user_email"] == user.email for r in results)
    assert all("user_agent" in r for r in results)


def test_activity_filter_by_action(staff_client, user):
    log_action(user=user, action="login")
    log_action(user=user, action="register")

    response = staff_client.get("/api/admin/activity/?action=login")
    assert response.status_code == 200
    assert response.data["results"]
    assert all(r["action"] == "login" for r in response.data["results"])


def test_actions_catalogue_lists_existing(staff_client, user):
    log_action(user=user, action="login")
    response = staff_client.get("/api/admin/actions/")
    assert response.status_code == 200
    assert "login" in response.data["actions"]


# ─── Auth audit hooks (they feed the admin activity stream) ──────────────────


def test_successful_login_is_audited_with_ip(api_client, user):
    response = api_client.post(
        "/api/auth/login/", {"email": user.email, "password": "testpass123"}
    )
    assert response.status_code == 200

    log = AuditLog.objects.filter(user=user, action="login").first()
    assert log is not None, "successful login must write an audit row"
    assert log.ip_address, "the row must carry the client IP"
    assert log.resource_type == "auth"


def test_failed_login_is_audited_with_ip(api_client, user):
    response = api_client.post(
        "/api/auth/login/", {"email": user.email, "password": "wrong-password"}
    )
    assert response.status_code == 401

    log = AuditLog.objects.filter(action="login_failed").first()
    assert log is not None, "failed login must write an audit row"
    assert log.ip_address, "the row must carry the client IP for the security view"
    assert log.user_id == user.id  # known account → attached to it


def test_register_is_audited(api_client):
    response = api_client.post(
        "/api/auth/register/",
        {
            "email": "audit-new@example.com",
            "username": "auditnew",
            "password": "StrongPass123!",
            "password_confirm": "StrongPass123!",
            "university": "MIT",
            "role": "student",
        },
    )
    assert response.status_code == 201

    from django.contrib.auth import get_user_model

    new_user = get_user_model().objects.get(email="audit-new@example.com")
    assert AuditLog.objects.filter(user=new_user, action="register").exists()


def test_change_password_is_audited(auth_client, user):
    response = auth_client.post(
        "/api/auth/change-password/",
        {"old_password": "testpass123", "new_password": "NewSecret456!"},
    )
    assert response.status_code == 200
    assert AuditLog.objects.filter(user=user, action="password_change").exists()
