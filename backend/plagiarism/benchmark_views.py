"""Cross-Institutional Benchmarking endpoint (plan feature #3).

POST /api/plagiarism/benchmark/ — rank a scan's scores (or a
hypothetical score) against anonymized, differentially-private aggregates
from PEER institutions.

Input is exactly one of:
  * ``scan_id`` — an owned, completed scan (foreign ids 404 like
    missing ones; incomplete scans 400).
  * ``score``   — a hypothetical 0-100 number for what-if comparison.

Isolation note: own module (mirroring ``defense_views.py``) so concurrent
edits to ``views.py`` cannot conflict.

Offline: no LLM, no external HTTP — aggregates are computed from the
local scan table with Laplace noise; throttle scope ``benchmark``.
"""

import logging
import math

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsEmailVerified
from services.benchmark import (
    benchmark_scan,
    benchmark_score,
)

from .models import PlagiarismScan

logger = logging.getLogger("apps")

COMPLETED_STATUSES = ("completed", "degraded")


class ScoreBenchmarkView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerified]
    throttle_scope = "benchmark"

    def post(self, request):
        # A JSON ARRAY body has no .get — it must 400, not 500.
        if not hasattr(request.data, "get"):
            return Response(
                {"error": "Request body must be a JSON object."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        has_scan = request.data.get("scan_id") is not None
        has_score = request.data.get("score") is not None
        if has_scan == has_score:
            return Response(
                {
                    "error": (
                        "Provide exactly one of 'scan_id' or 'score'."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if has_scan:
            scan_id = request.data.get("scan_id")
            if not isinstance(scan_id, int) or isinstance(scan_id, bool):
                return Response(
                    {"error": "scan_id must be an integer."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            scan = PlagiarismScan.objects.filter(
                id=scan_id, user=request.user
            ).first()
            if scan is None:
                return Response(
                    {"error": "Scan not found"},
                    status=status.HTTP_404_NOT_FOUND,
                )
            if scan.status not in COMPLETED_STATUSES:
                return Response(
                    {"error": "This scan has no scores to benchmark yet."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            # benchmark_scan never raises; DP noise stays server-side.
            return Response(
                benchmark_scan(scan, request.user),
                status=status.HTTP_200_OK,
            )

        raw_score = request.data.get("score")
        if isinstance(raw_score, bool) or not isinstance(
            raw_score, (int, float)
        ):
            return Response(
                {"error": "score must be a number between 0 and 100."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        score = float(raw_score)
        if not math.isfinite(score) or not 0.0 <= score <= 100.0:
            return Response(
                {"error": "score must be a number between 0 and 100."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            benchmark_score(score, request.user),
            status=status.HTTP_200_OK,
        )
