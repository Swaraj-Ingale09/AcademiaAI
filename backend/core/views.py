import logging
import shutil
from datetime import timedelta

from django.core.cache import cache
from django.db import connection
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.decorators import api_view, permission_classes
from services.writing_analyzer import WritingAnalyzer

logger = logging.getLogger("apps")


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def health_check(request):
    checks = {}

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        checks["database"] = "ok"
    except Exception as e:
        checks["database"] = f"error: {str(e)[:200]}"

    try:
        cache.set("_health_check", "ok", 5)
        val = cache.get("_health_check")
        checks["redis"] = "ok" if val == "ok" else "error: value mismatch"
    except Exception as e:
        checks["redis"] = f"error: {str(e)[:200]}"

    try:
        usage = shutil.disk_usage("/")
        free_gb = round(usage.free / (1024 ** 3), 2)
        total_gb = round(usage.total / (1024 ** 3), 2)
        pct_free = round((usage.free / usage.total) * 100, 1)
        checks["disk"] = {
            "free_gb": free_gb,
            "total_gb": total_gb,
            "percent_free": pct_free,
            "status": "ok" if pct_free > 10 else "warning",
        }
    except Exception as e:
        checks["disk"] = f"error: {str(e)[:200]}"

    overall = "ok" if all(
        v == "ok" or (isinstance(v, dict) and v.get("status") == "ok")
        for v in checks.values()
    ) else "degraded"

    # A dead database means the app cannot serve anything — report 503 so
    # load balancers/uptime checks stop routing traffic here. Redis/disk
    # problems only degrade (LocMem fallback, disk warning) and stay 200.
    if checks.get("database") != "ok":
        return Response(
            {"status": "unhealthy", "checks": checks},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    return Response({"status": overall, "checks": checks})


@api_view(["GET"])
# Admin-only: these are platform-wide numbers (total scans across every
# user, active users, error rate) — not personal stats. Regular accounts
# get their own numbers from /api/auth/stats/ instead, and the frontend
# never calls this endpoint unless the profile says is_admin.
@permission_classes([permissions.IsAdminUser])
def metrics_view(request):
    from plagiarism.models import PlagiarismScan
    from core.audit import AuditLog

    now = timezone.now()
    thirty_days_ago = now - timedelta(days=30)

    total_scans = PlagiarismScan.objects.count()
    recent_scans = PlagiarismScan.objects.filter(scanned_at__gte=thirty_days_ago)

    scans_last_30 = recent_scans.count()
    from django.db.models import Avg

    avg_scan_time = recent_scans.aggregate(
        avg_time=Avg("scan_duration_ms")
    )["avg_time"] or 0

    total_errors = AuditLog.objects.filter(
        action="scan_failed", created_at__gte=thirty_days_ago
    ).count()
    total_actions = AuditLog.objects.filter(created_at__gte=thirty_days_ago).count()
    error_rate = round((total_errors / total_actions * 100), 2) if total_actions > 0 else 0.0

    active_users = AuditLog.objects.filter(
        created_at__gte=thirty_days_ago
    ).values("user").distinct().count()

    return Response({
        "total_scans": total_scans,
        "scans_last_30_days": scans_last_30,
        "active_users_30_days": active_users,
        "avg_scan_time_ms": round(avg_scan_time, 1),
        "error_rate_percent": error_rate,
        "period": "30_days",
    })


class WritingAnalysisView(APIView):
    """Analyze writing quality: readability, grade level, style metrics."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        text = request.data.get("text", "").strip()
        if not text:
            return Response({"error": "Text is required"}, status=status.HTTP_400_BAD_REQUEST)
        if len(text) < 50:
            return Response({"error": "Text too short for analysis (min 50 characters)"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            analyzer = WritingAnalyzer()
            result = analyzer.analyze(text)
            return Response(result)
        except Exception as e:
            logger.error(f"Writing analysis failed: {e}", exc_info=True)
            return Response({"error": f"Analysis failed: {str(e)[:200]}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DocumentCompareView(APIView):
    """Compare two texts for similarity."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        text1 = request.data.get("text1", "").strip()
        text2 = request.data.get("text2", "").strip()

        if not text1 or not text2:
            return Response({"error": "Both text1 and text2 are required"}, status=status.HTTP_400_BAD_REQUEST)
        if len(text1) < 20 or len(text2) < 20:
            return Response({"error": "Both texts must be at least 20 characters"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            analyzer = WritingAnalyzer()
            result = analyzer.compare_texts(text1, text2)
            return Response(result)
        except Exception as e:
            logger.error(f"Document comparison failed: {e}", exc_info=True)
            return Response({"error": f"Comparison failed: {str(e)[:200]}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
