"""Predictive Integrity Analytics endpoint (plan feature #1).

POST /api/plagiarism/predict/ — predict similarity/AI scores for a piece
of text BEFORE running a full scan, with peer percentile, risk factors,
recommendations and an early warning.

Isolation note: lives in its own module (mirroring ``defense_views.py``)
so concurrent edits to ``views.py`` in other sessions cannot conflict.

PIA is fully offline — no LLM call, no quota, no external HTTP — so it
gets its own (generous) throttle scope instead of the LLM scopes.
"""

import logging

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsEmailVerified
from ml.pia import MAX_CHARS, MIN_WORDS, predict

logger = logging.getLogger("apps")


class PredictIntegrityView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerified]
    throttle_scope = "pia"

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
        if len(text.split()) < MIN_WORDS:
            return Response(
                {
                    "error": (
                        f"Text must be at least {MIN_WORDS} words to "
                        "predict integrity scores."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(text) > MAX_CHARS:
            return Response(
                {
                    "error": (
                        f"Text too long. Maximum is {MAX_CHARS:,} "
                        "characters."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # predict() never raises and never touches the network/quota.
        result = predict(text, user=request.user)
        return Response(result, status=status.HTTP_200_OK)
