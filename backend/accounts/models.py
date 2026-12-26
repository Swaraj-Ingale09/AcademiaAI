import secrets
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import F
from django.utils import timezone


class User(AbstractUser):
    ROLE_CHOICES = [
        ("student", "Student"),
        ("researcher", "Researcher"),
        ("advisor", "Advisor"),
    ]

    email = models.EmailField(unique=True)
    university = models.CharField(max_length=255, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="student")
    is_premium = models.BooleanField(default=False)
    premium_expires_at = models.DateTimeField(null=True, blank=True)
    storage_used = models.BigIntegerField(default=0)
    storage_limit = models.BigIntegerField(default=1073741824)  # 1GB default
    scans_this_month = models.IntegerField(default=0)
    scans_limit = models.IntegerField(default=50)
    monthly_reset_at = models.DateTimeField(null=True, blank=True)
    email_verified = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    failed_login_attempts = models.IntegerField(default=0)
    last_failed_login = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        indexes = [
            models.Index(fields=["email"]),
            models.Index(fields=["role"]),
            models.Index(fields=["is_premium"]),
        ]

    def __str__(self):
        return self.email

    @property
    def is_admin(self):
        """Staff or superuser — the gate for the admin console.

        Exposed on the profile serializer so the frontend can route
        /dashboard to the system-monitoring view. Server-side enforcement
        lives on the admin-only endpoints themselves (IsAdminUser); this
        flag only decides what to *show*.
        """
        return bool(self.is_staff or self.is_superuser)

    @property
    def storage_used_mb(self):
        return round(self.storage_used / (1024 * 1024), 2)

    @property
    def storage_limit_mb(self):
        return round(self.storage_limit / (1024 * 1024), 2)

    @property
    def can_scan(self):
        return self.scans_this_month < self.scans_limit or self.is_premium

    def increment_scans(self):
        """Atomically increment scan count to prevent race conditions."""
        User.objects.filter(id=self.id).update(scans_this_month=F("scans_this_month") + 1)
        self.refresh_from_db()

    def add_storage(self, bytes_count):
        """Atomically add storage usage to prevent race conditions."""
        User.objects.filter(id=self.id).update(storage_used=F("storage_used") + bytes_count)
        self.refresh_from_db()

    @property
    def has_storage_available(self):
        """Check if user has storage quota available."""
        return self.is_premium or self.storage_used < self.storage_limit


class PasswordResetToken(models.Model):
    """Store password reset tokens with expiry and attempt tracking."""

    user = models.ForeignKey(
        "User",
        on_delete=models.CASCADE,
        related_name="password_reset_tokens",
    )
    email = models.EmailField()
    token = models.CharField(max_length=6, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)
    used_at = models.DateTimeField(null=True, blank=True)
    attempts = models.IntegerField(default=0)

    def is_valid(self):
        if self.is_used:
            return False
        if timezone.now() > self.expires_at:
            return False
        if self.attempts >= 5:
            return False
        return True

    def mark_used(self):
        self.is_used = True
        self.used_at = timezone.now()
        self.save()

    def increment_attempts(self):
        self.attempts += 1
        self.save()

    @staticmethod
    def generate_token():
        return "".join(secrets.choice("0123456789") for _ in range(6))

    def __str__(self):
        return f"{self.user.email} - Password Reset Token"

    class Meta:
        db_table = "password_reset_tokens"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["token"]),
        ]
