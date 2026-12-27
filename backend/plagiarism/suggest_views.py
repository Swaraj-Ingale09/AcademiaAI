"""Ethical Safe-Suggest endpoint (ultimate-feature-enhancement-plan #7).

POST /api/plagiarism/suggest/ — improve the student's own text with a
verified safety guarantee: every shipped suggestion passes offline
AI-detection + original-wording preservation checks, or it is refused
with the risk metrics attached.

Isolation note: lives in its own module (mirroring ``defense_views.py``)
so concurrent edits to ``views.py`` in other sessions cannot conflict.

Quota policy: unlike the fixer endpoints (which 429 when the daily AI
limit is hit), safe-suggest degrades to its deterministic offline
template — a suggestion engine the quota cannot silence — so this
endpoint answers 200 in every case.
"""

import logging

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsEmailVerified
from services.safe_suggest import (
    MAX_SUGGEST_CHARS,
    MIN_SUGGEST_WORDS,
    suggest,
)

logger = logging.getLogger("apps")


class SafeSuggestView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerified]
    throttle_scope = "safe_suggest"

    def post(self, request):
        # A JSON ARRAY body has no .get — it must 400, not 500.
        if not hasattr(request.data, "get"):
            return Response(
                {"error": "Request body must be a JSON object."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        text = request.data.get("text", "")
        if not isinstance(text, str):
            return Response(
                {"error": "text must be a string."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(text.split()) < MIN_SUGGEST_WORDS:
            return Response(
                {
                    "error": (
                        f"Text must be at least {MIN_SUGGEST_WORDS} words "
                        "to improve."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(text) > MAX_SUGGEST_CHARS:
            return Response(
                {
                    "error": (
                        f"Text too long. Maximum is {MAX_SUGGEST_CHARS:,} "
                        "characters."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # suggest() never raises and always returns success=True.
        result = suggest(
            text,
            goal=request.data.get("goal", "all"),
            risk_threshold=request.data.get("risk_threshold"),
        )
        return Response(result, status=status.HTTP_200_OK)
