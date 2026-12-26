"""Admin console API.

Everything here is platform-wide data: user roster with usage, feature
adoption, the audit stream (IPs / user agents), and overview KPIs. All
views are IsAdminUser — the frontend only calls them when the profile
says is_admin, but the server enforces it regardless.

Personal numbers for regular accounts live in /api/auth/stats/ and
/api/auth/activity/ instead; nothing here is reachable by them.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import models
from django.db.models import Avg, Count, OuterRef, Subquery
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework import generics, permissions, serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from core.audit import AuditLog
from documents.models import Citation, Document, StandardsCheck
from plagiarism.models import GrammarCheck, PlagiarismScan, RewriteHistory

User = get_user_model()


class AdminPagination(PageNumberPagination):
    page_size = 15
    page_size_query_param = "page_size"
    max_page_size = 50


# ─── Overview KPIs ───────────────────────────────────────────────────────────


class AdminOverviewView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        now = timezone.now()
        d7 = now - timedelta(days=7)
        d30 = now - timedelta(days=30)

        completed = PlagiarismScan.objects.filter(status="completed").count()
        failed = PlagiarismScan.objects.filter(status="failed").count()
        judged = completed + failed

        scans_30 = PlagiarismScan.objects.filter(scanned_at__gte=d30)
        avg_duration = (
            scans_30.aggregate(v=Avg("scan_duration_ms"))["v"] or 0
        )
        avg_similarity = (
            scans_30.aggregate(v=Avg("overall_score"))["v"] or 0
        )

        events_30 = AuditLog.objects.filter(created_at__gte=d30)
        errors_30 = events_30.filter(action="scan_failed").count()
        active_users = (
            events_30.filter(user__isnull=False).values("user").distinct().count()
        )
        logins_30 = events_30.filter(action="login").count()

        role_rows = User.objects.values("role").annotate(n=Count("id")).values_list(
            "role", "n"
        )

        return Response(
            {
                "users": {
                    "total": User.objects.count(),
                    "active_30d": active_users,
                    "new_7d": User.objects.filter(date_joined__gte=d7).count(),
                    "new_30d": User.objects.filter(date_joined__gte=d30).count(),
                    "premium": User.objects.filter(is_premium=True).count(),
                    "verified": User.objects.filter(email_verified=True).count(),
                    "by_role": {role: n for role, n in role_rows},
                },
                "scans": {
                    "total": PlagiarismScan.objects.count(),
                    "last_30d": scans_30.count(),
                    "completed": completed,
                    "failed": failed,
                    # "accuracy" = share of scans that produced a result
                    "success_rate_percent": (
                        round(completed / judged * 100, 1) if judged else 100.0
                    ),
                    "avg_duration_ms": round(avg_duration, 1),
                    "avg_similarity_percent": round(avg_similarity, 1),
                },
                "activity": {
                    "logins_30d": logins_30,
                    "events_30d": events_30.count(),
                    "error_rate_percent": (
                        round(errors_30 / events_30.count() * 100, 2)
                        if events_30.count()
                        else 0.0
                    ),
                    "scans_per_active_user": (
                        round(scans_30.count() / active_users, 1)
                        if active_users
                        else 0.0
                    ),
                },
                "period": "30_days",
            }
        )


# ─── User roster ─────────────────────────────────────────────────────────────


class AdminUserSerializer(serializers.ModelSerializer):
    total_scans = serializers.IntegerField(read_only=True)
    last_ip = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "email", "username", "role", "university",
            "is_premium", "email_verified", "is_active",
            "scans_this_month", "scans_limit",
            "storage_used_mb", "date_joined", "last_login",
            "total_scans", "last_ip", "status",
        ]
        read_only_fields = fields

    def get_last_ip(self, obj) -> str | None:
        return getattr(obj, "last_ip", None)

    def get_status(self, obj) -> str:
        if not obj.is_active:
            return "disabled"
        if not obj.email_verified:
            return "unverified"
        return "active"


class AdminUsersView(generics.ListAPIView):
    """Roster with per-user usage: scan totals, quota, last login, last IP."""

    permission_classes = [permissions.IsAdminUser]
    serializer_class = AdminUserSerializer
    pagination_class = AdminPagination

    def get_queryset(self):
        last_ip = (
            AuditLog.objects.filter(user_id=OuterRef("pk"))
            .order_by("-created_at")
            .values("ip_address")[:1]
        )
        qs = User.objects.annotate(
            total_scans=Count("scans", distinct=True),
            last_ip=Subquery(last_ip),
        ).order_by("-date_joined")

        search = (self.request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                models.Q(email__icontains=search)
                | models.Q(username__icontains=search)
                | models.Q(university__icontains=search)
                | models.Q(role__icontains=search)
            )

        role = (self.request.query_params.get("role") or "").strip()
        if role:
            qs = qs.filter(role=role)

        plan = (self.request.query_params.get("plan") or "").strip()
        if plan == "premium":
            qs = qs.filter(is_premium=True)
        elif plan == "free":
            qs = qs.filter(is_premium=False)

        return qs


# ─── Feature adoption ────────────────────────────────────────────────────────


class AdminFeatureUsageView(APIView):
    """All-time totals plus a zero-filled 30-day daily series (for charts)."""

    permission_classes = [permissions.IsAdminUser]
    DAYS = 30

    @staticmethod
    def _per_day(qs, field, since):
        rows = (
            qs.filter(**{f"{field}__gte": since})
            .annotate(day=TruncDate(field))
            .values("day")
            .annotate(n=Count("id"))
            .values_list("day", "n")
        )
        return {str(day): n for day, n in rows}

    def get(self, request):
        now = timezone.now()
        since = now - timedelta(days=self.DAYS - 1)

        daily = {
            "scans": self._per_day(PlagiarismScan.objects.all(), "scanned_at", since),
            "ai_detects": self._per_day(
                AuditLog.objects.filter(action="ai_detect"), "created_at", since
            ),
            "paraphrases": self._per_day(
                RewriteHistory.objects.exclude(mode="humanize"), "created_at", since
            ),
            "humanizes": self._per_day(
                RewriteHistory.objects.filter(mode="humanize"), "created_at", since
            ),
            "grammar_checks": self._per_day(
                GrammarCheck.objects.all(), "created_at", since
            ),
            "documents": self._per_day(Document.objects.all(), "created_at", since),
        }

        series = []
        for i in range(self.DAYS - 1, -1, -1):
            key = str((now - timedelta(days=i)).date())
            series.append(
                {
                    "date": key,
                    **{name: per.get(key, 0) for name, per in daily.items()},
                }
            )

        return Response(
            {
                "period_days": self.DAYS,
                "totals": {
                    "scans": PlagiarismScan.objects.count(),
                    "ai_detects": AuditLog.objects.filter(action="ai_detect").count(),
                    "paraphrases": RewriteHistory.objects.exclude(mode="humanize").count(),
                    "humanizes": RewriteHistory.objects.filter(mode="humanize").count(),
                    "grammar_checks": GrammarCheck.objects.count(),
                    "documents": Document.objects.count(),
                    "citations": Citation.objects.count(),
                    "format_checks": StandardsCheck.objects.count(),
                },
                "daily": series,
            }
        )


# ─── Audit stream (IPs, user agents) ─────────────────────────────────────────


class AdminActivitySerializer(serializers.ModelSerializer):
    user_email = serializers.SerializerMethodField()
    user_agent = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            "id", "action", "user_email", "resource_type", "resource_id",
            "ip_address", "user_agent", "details", "created_at",
        ]

    def get_user_email(self, obj) -> str | None:
        return obj.user.email if obj.user else None

    def get_user_agent(self, obj) -> str:
        # Raw UAs run to hundreds of bytes; the panel shows one line.
        return (obj.user_agent or "")[:160]


class AdminActivityView(generics.ListAPIView):
    """Recent audit entries with client IP + user agent, filterable."""

    permission_classes = [permissions.IsAdminUser]
    serializer_class = AdminActivitySerializer
    pagination_class = AdminPagination

    def get_queryset(self):
        qs = AuditLog.objects.select_related("user")

        action = (self.request.query_params.get("action") or "").strip()
        if action:
            qs = qs.filter(action=action)

        search = (self.request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                models.Q(user__email__icontains=search)
                | models.Q(ip_address__icontains=search)
            )

        return qs


# ─── Actions catalogue (drives the filter dropdown) ──────────────────────────


class AdminActionsView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        rows = (
            AuditLog.objects.values("action")
            .annotate(n=Count("id"))
            .order_by("-n")
        )
        return Response({"actions": [r["action"] for r in rows]})
