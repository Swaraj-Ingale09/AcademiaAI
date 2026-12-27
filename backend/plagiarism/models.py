from django.db import models
from django.conf import settings

# Collaboration models live in their own module (isolation from
# concurrent sessions); imported here so Django's app registry sees them.
from .collab_models import CollabSession, CollabContribution  # noqa: F401


class PlagiarismScan(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("processing", "Processing"),
        ("completed", "Completed"),
        ("degraded", "Degraded"),
        ("failed", "Failed"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="scans"
    )
    document_name = models.CharField(max_length=255)
    original_text = models.TextField()
    overall_score = models.FloatField(default=0.0)
    ai_generated_score = models.FloatField(default=0.0)
    word_count = models.IntegerField(default=0)
    sentence_count = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="completed")
    scan_duration_ms = models.IntegerField(default=0)
    sources_searched = models.IntegerField(default=0)
    scanned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-scanned_at"]
        indexes = [
            models.Index(fields=["user", "-scanned_at"]),
            models.Index(fields=["overall_score"]),
            models.Index(fields=["status"]),
            models.Index(fields=["user", "status"], name="scan_user_status_idx"),
        ]

    def __str__(self):
        return f"{self.document_name} - {self.overall_score}%"


class PlagiarismMatch(models.Model):
    MATCH_TYPES = [
        ("exact", "Exact Match"),
        ("paraphrased", "Paraphrased"),
        ("structural", "Structural Match"),
        ("partial", "Partial Match"),
        ("ai", "AI Generated"),
    ]

    scan = models.ForeignKey(
        PlagiarismScan, on_delete=models.CASCADE, related_name="matches"
    )
    matched_text = models.TextField()
    source_url = models.URLField(blank=True, max_length=2048)
    source_title = models.CharField(max_length=500, blank=True)
    source_snippet = models.TextField(blank=True)
    similarity_score = models.FloatField()
    match_type = models.CharField(max_length=20, choices=MATCH_TYPES)
    position_start = models.IntegerField()
    position_end = models.IntegerField()
    confidence = models.FloatField(default=0.85)
    engine = models.CharField(max_length=50, default="combined")

    class Meta:
        indexes = [
            models.Index(fields=["scan", "similarity_score"]),
            models.Index(fields=["match_type"]),
        ]

    def __str__(self):
        return f"Match: {self.similarity_score}% - {self.match_type}"


class AIScanResult(models.Model):
    """Stores detailed AI detection results."""

    scan = models.OneToOneField(
        PlagiarismScan, on_delete=models.CASCADE, related_name="ai_result"
    )
    overall_score = models.FloatField(default=0.0)
    confidence = models.FloatField(default=0.0)
    paragraph_scores = models.JSONField(default=list)
    sentence_scores = models.JSONField(default=list)
    metrics = models.JSONField(default=dict)
    model_version = models.CharField(max_length=50, default="v1.0")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["overall_score"]),
        ]

    def __str__(self):
        return f"AI Detection: {self.overall_score}% (confidence: {self.confidence}%)"


class RewriteHistory(models.Model):
    """Stores paraphrase/rewrite history for users."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="rewrite_history"
    )
    original_text = models.TextField()
    rewritten_text = models.TextField()
    mode = models.CharField(max_length=50, default="standard")
    original_word_count = models.IntegerField(default=0)
    rewritten_word_count = models.IntegerField(default=0)
    change_percentage = models.FloatField(default=0.0)
    duration_ms = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["mode"]),
        ]

    def __str__(self):
        return f"Rewrite ({self.mode}) - {self.change_percentage}% changed"


class GrammarCheck(models.Model):
    """Stores grammar check history for users."""

    MODE_CHOICES = [
        ("standard", "Standard"),
        ("academic", "Academic"),
        ("esl", "ESL"),
        ("strict", "Strict"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="grammar_checks"
    )
    text = models.TextField()
    corrected_text = models.TextField(blank=True)
    issues = models.JSONField(default=list)
    score = models.FloatField(default=0.0)
    mode = models.CharField(max_length=20, choices=MODE_CHOICES, default="standard")
    issue_count = models.IntegerField(default=0)
    duration_ms = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["mode"]),
        ]

    def __str__(self):
        return f"Grammar ({self.mode}) - Score: {self.score}"
