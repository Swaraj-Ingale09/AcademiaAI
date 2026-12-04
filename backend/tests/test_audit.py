import pytest
from django.utils import timezone
from datetime import timedelta
from unittest.mock import MagicMock

from core.audit import AuditLog, log_action, cleanup_old_logs, _get_client_ip, _get_user_agent


@pytest.mark.django_db
class TestActionLogged:
    def test_action_logged(self, user):
        log_action(user=user, action="login", resource_type="auth")
        assert AuditLog.objects.filter(user=user, action="login").exists()

    def test_action_logged_with_details(self, user):
        log_action(
            user=user,
            action="scan_started",
            resource_type="plagiarism_scan",
            resource_id=42,
            details={"document_name": "test.pdf"},
        )
        log = AuditLog.objects.get(user=user, action="scan_started")
        assert log.resource_type == "plagiarism_scan"
        assert log.resource_id == 42
        assert log.details["document_name"] == "test.pdf"

    def test_action_logged_without_user(self):
        log_action(user=None, action="login", resource_type="auth")
        assert AuditLog.objects.filter(user=None, action="login").exists()

    def test_action_logged_with_empty_details(self, user):
        log_action(user=user, action="register")
        log = AuditLog.objects.get(user=user, action="register")
        assert log.details == {}

    def test_action_logged_with_all_actions(self, user):
        actions = [
            "scan_started", "scan_completed", "scan_failed",
            "login", "register", "password_change", "password_reset",
            "email_verify", "file_upload", "document_create",
        ]
        for action in actions:
            log_action(user=user, action=action)
        assert AuditLog.objects.filter(user=user).count() == len(actions)


@pytest.mark.django_db
class TestLogContainsIp:
    def test_log_contains_ip(self, user):
        request = MagicMock()
        request.META = {
            "REMOTE_ADDR": "192.168.1.100",
            "HTTP_USER_AGENT": "Mozilla/5.0",
        }
        log_action(user=user, action="login", request=request)
        log = AuditLog.objects.get(user=user, action="login")
        assert log.ip_address == "192.168.1.100"
        assert log.user_agent == "Mozilla/5.0"

    def test_log_contains_forwarded_for_ip(self, user):
        request = MagicMock()
        request.META = {
            "HTTP_X_FORWARDED_FOR": "10.0.0.1, 192.168.1.100",
            "HTTP_USER_AGENT": "TestAgent/1.0",
        }
        log_action(user=user, action="login", request=request)
        log = AuditLog.objects.get(user=user, action="login")
        assert log.ip_address == "10.0.0.1"
        assert log.user_agent == "TestAgent/1.0"

    def test_log_no_request(self, user):
        log_action(user=user, action="login", request=None)
        log = AuditLog.objects.get(user=user, action="login")
        assert log.ip_address is None
        assert log.user_agent == ""

    def test_get_client_ip_no_request(self):
        assert _get_client_ip(None) is None

    def test_get_user_agent_no_request(self):
        assert _get_user_agent(None) == ""

    def test_get_client_ip_with_forwarded_for(self):
        request = MagicMock()
        request.META = {"HTTP_X_FORWARDED_FOR": "10.0.0.1, 192.168.1.100"}
        assert _get_client_ip(request) == "10.0.0.1"

    def test_get_client_ip_without_forwarded_for(self):
        request = MagicMock()
        request.META = {"REMOTE_ADDR": "192.168.1.1"}
        assert _get_client_ip(request) == "192.168.1.1"


@pytest.mark.django_db
class TestCleanupOldLogs:
    def test_cleanup_old_logs(self, user):
        old_cutoff = timezone.now() - timedelta(days=91)
        log = AuditLog.objects.create(user=user, action="login")
        AuditLog.objects.filter(id=log.id).update(created_at=old_cutoff)
        recent_log = AuditLog.objects.create(user=user, action="register")
        deleted = cleanup_old_logs()
        assert deleted == 1
        assert not AuditLog.objects.filter(id=log.id).exists()
        assert AuditLog.objects.filter(id=recent_log.id).exists()

    def test_cleanup_old_logs_no_old_entries(self, user):
        log = AuditLog.objects.create(user=user, action="login")
        deleted = cleanup_old_logs()
        assert deleted == 0
        assert AuditLog.objects.filter(id=log.id).exists()

    def test_cleanup_old_logs_empty(self):
        deleted = cleanup_old_logs()
        assert deleted == 0

    def test_cleanup_old_logs_multiple(self, user):
        old_cutoff = timezone.now() - timedelta(days=91)
        logs = []
        for i in range(5):
            log = AuditLog.objects.create(user=user, action="login")
            logs.append(log)
        AuditLog.objects.filter(id__in=[l.id for l in logs]).update(created_at=old_cutoff)
        deleted = cleanup_old_logs()
        assert deleted == 5

    def test_cleanup_preserves_recent(self, user):
        log = AuditLog.objects.create(user=user, action="login")
        deleted = cleanup_old_logs()
        assert deleted == 0
        assert AuditLog.objects.filter(id=log.id).exists()


@pytest.mark.django_db
class TestAuditLogModel:
    def test_audit_log_str(self, user):
        log = AuditLog.objects.create(user=user, action="login")
        assert str(user.id) in str(log)
        assert "login" in str(log)

    def test_audit_log_str_no_user(self):
        log = AuditLog.objects.create(user=None, action="login")
        assert "None" in str(log)

    def test_audit_log_ordering(self, user):
        log1 = AuditLog.objects.create(user=user, action="login")
        log2 = AuditLog.objects.create(user=user, action="register")
        logs = list(AuditLog.objects.all())
        assert logs[0].id == log2.id
        assert logs[1].id == log1.id
