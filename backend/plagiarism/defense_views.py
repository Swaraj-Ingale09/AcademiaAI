"""AI Defense Assistant endpoint (ultimate-feature-enhancement-plan #4).

POST /api/plagiarism/defense/<scan_id>/ — turn a finished scan into a
committee-ready defense document (summary, predicted challenges with
counter-arguments, per-match action plan).

Ownership rule: scans are private. Another user's scan id must be
indistinguishable from a missing one (404, never 403) — a 403 would
confirm the scan exists.
"""

import logging

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsEmailVerified
from services.defense_assistant import generate_defense, MAX_DEFENSE_CHARS

from .models import PlagiarismScan, PlagiarismMatch

logger = logging.getLogger("apps")

# Statuses whose results are complete enough to defend.
DEFENSIBLE_STATUSES = ("completed", "degraded")

MATCH_FIELDS = (
    "id",
    "match_type",
    "similarity_score",
    "source_title",
    "source_url",
    "matched_text",
)


class DefenseAssistantView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerified]
    throttle_scope = "defense"

    def post(self, request, scan_id):
        # A JSON ARRAY body has no .get — it must 400, not 500.
        if not hasattr(request.data, "get"):
            return Response(
                {"error": "Request body must be a JSON object."},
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

        if scan.status not in DEFENSIBLE_STATUSES:
            return Response(
                {"error": "This scan has no results to defend yet."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        defense_text = request.data.get("defense_text", "")
        if defense_text is None:
            defense_text = ""
        # Non-string payloads (list/dict/int) must not reach len()/prompt.
        if not isinstance(defense_text, str):
            return Response(
                {"error": "defense_text must be a string."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(defense_text) > MAX_DEFENSE_CHARS:
            return Response(
                {
                    "error": (
                        f"defense_text too long. "
                        f"Maximum is {MAX_DEFENSE_CHARS:,} characters."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        matches = list(
            PlagiarismMatch.objects.filter(scan=scan)
            .order_by("id")          # deterministic recommendation order
            .values(*MATCH_FIELDS)
        )

        # generate_defense NEVER raises and always returns success=True with
        # a document (LLM failure degrades to the deterministic template).
        result = generate_defense(scan, matches, defense_text=defense_text)
        return Response(result, status=status.HTTP_200_OK)
