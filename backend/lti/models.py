from django.db import models
from django.conf import settings


class LTIDeployment(models.Model):
    client_id = models.CharField(max_length=255, unique=True)
    deployment_id = models.CharField(max_length=255)
    issuer = models.URLField(max_length=2048)
    public_key = models.TextField(blank=True)
    client_secret = models.CharField(max_length=512)
    tool_platform_name = models.CharField(max_length=255, blank=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["client_id"]),
            models.Index(fields=["issuer", "deployment_id"]),
        ]

    def __str__(self):
        return f"{self.issuer} ({self.client_id})"


class LTIScore(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("sent", "Sent"),
        ("failed", "Failed"),
    ]

    deployment = models.ForeignKey(
        LTIDeployment, on_delete=models.CASCADE, related_name="scores"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lti_scores"
    )
    lineitem_id = models.URLField(max_length=2048)
    score_value = models.FloatField()
    score_maximum = models.FloatField(default=1.0)
    comment = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    resource_link_id = models.CharField(max_length=255, blank=True)
    response_data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["deployment", "user"]),
            models.Index(fields=["lineitem_id"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"Score {self.score_value}/{self.score_maximum} for {self.user}"
