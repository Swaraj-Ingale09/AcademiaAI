from django.conf import settings
from django.db import models
from django.utils import timezone


class AuditLog(models.Model):
    ACTION_CHOICES = [
        ("scan_started", "Scan Started"),
        ("scan_completed", "Scan Completed"),
        ("scan_failed", "Scan Failed"),
        ("login", "Login"),
        ("register", "Register"),
        ("password_change", "Password Change"),
        ("password_reset", "Password Reset"),
        ("email_verify", "Email Verify"),
        ("file_upload", "File Upload"),
        ("document_create", "Document Create"),
        # Stateless feature (no history table) — the audit row is the only
        # record of usage, and it also carries IP/user-agent for the admin
        # console's activity stream.
        ("ai_detect", "AI Detect"),
        ("login_failed", "Login Failed"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=50, choices=ACTION_CHOICES, db_index=True)
    resource_type = models.CharField(max_length=100, blank=True, default="")
    resource_id = models.IntegerField(null=True, blank=True)
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["action", "created_at"]),
            models.Index(fields=["user", "action"]),
            models.Index(fields=["resource_type", "resource_id"]),
        ]

    def __str__(self):
        return f"{self.action} by {self.user_id} at {self.created_at}"


def _get_client_ip(request):
    if request is None:
        return None
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _get_user_agent(request):
    if request is None:
        return ""
    return request.META.get("HTTP_USER_AGENT", "")


def log_action(user, action, resource_type="", resource_id=None, request=None, details=None):
    ip = _get_client_ip(request)
    ua = _get_user_agent(request)
    AuditLog.objects.create(
        user=user,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details or {},
        ip_address=ip,
        user_agent=ua,
    )


def cleanup_old_logs():
    # timezone.timedelta does not exist (AttributeError) — use datetime's.
    from datetime import timedelta
    cutoff = timezone.now() - timedelta(days=90)
    deleted, _ = AuditLog.objects.filter(created_at__lt=cutoff).delete()
    return deleted
