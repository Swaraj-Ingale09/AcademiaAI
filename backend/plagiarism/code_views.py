"""Code similarity endpoint (multimodal detection — plan feature #5).

POST /api/plagiarism/code-similarity/ — AST-structural comparison of two
programming-assignment snippets (Python via stdlib ``ast`` canonicalised
AST; JavaScript/Java/C via normalised token streams).

Isolation note: own module (mirroring ``defense_views.py``) so
concurrent edits to ``views.py`` cannot conflict.

Offline: pure CPU, no LLM, no network — throttle scope
``code_similarity``.
"""

import logging

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsEmailVerified
from services.code_similarity import (
    MAX_CODE_CHARS,
    MIN_CODE_CHARS,
    VALID_LANGUAGES,
    compare,
)

logger = logging.getLogger("apps")


class CodeSimilarityView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerified]
    throttle_scope = "code_similarity"

    def post(self, request):
        # A JSON ARRAY body has no .get — it must 400, not 500.
        if not hasattr(request.data, "get"):
            return Response(
                {"error": "Request body must be a JSON object."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        code_a = request.data.get("code_a")
        code_b = request.data.get("code_b")
        for label, code in (("code_a", code_a), ("code_b", code_b)):
            if not isinstance(code, str):
                return Response(
                    {"error": f"{label} must be a string."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if len(code.strip()) < MIN_CODE_CHARS:
                return Response(
                    {
                        "error": (
                            f"{label} must be at least {MIN_CODE_CHARS} "
                            "characters of code."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if len(code) > MAX_CODE_CHARS:
                return Response(
                    {
                        "error": (
                            f"{label} is too long (max "
                            f"{MAX_CODE_CHARS:,} characters)."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        language = request.data.get("language")
        if (
            not isinstance(language, str)
            or language.strip().lower() not in VALID_LANGUAGES
        ):
            language = None

        # compare() never raises; syntax errors fall back to lexical.
        result = compare(code_a, code_b, language=language)
        if not result.get("success"):
            return Response(
                {"error": result.get("error", "Comparison failed.")},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(result, status=status.HTTP_200_OK)
