"""Citation Graph endpoint (ultimate-feature-enhancement-plan #2).

POST /api/documents/citation-graph/ — build a directed knowledge graph
(claims → supports/contradicts → sources) from the submitted text plus an
optional scan's matches and/or the user's stored citations. Returns nodes,
edges, gap alerts, stats and an automatic reference list.

Isolation note: this lives in its own module (mirroring
``plagiarism/defense_views.py``) so concurrent edits to ``views.py`` in
other sessions cannot conflict with it.

Ownership: citations are fetched owner-scoped (foreign ids silently
exclude themselves — no existence leak); a foreign ``scan_id`` is a 404
identical to a missing one.
"""

import logging

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from services.citation_graph import (
    MAX_SOURCES,
    VALID_STYLES,
    build_graph,
)

from .models import Citation
from plagiarism.models import PlagiarismScan, PlagiarismMatch

logger = logging.getLogger("apps")

MIN_TEXT_WORDS = 30
MAX_TEXT_CHARS = 100_000
MAX_CITATION_IDS = 10
DEFENSIBLE_STATUSES = ("completed", "degraded")

MATCH_FIELDS = (
    "source_title",
    "source_url",
    "matched_text",
    "source_snippet",
    "similarity_score",
)


def _source_from_match(row: dict) -> dict:
    snippet = row.get("matched_text") or row.get("source_snippet") or ""
    if not isinstance(snippet, str):
        snippet = ""
    return {
        "title": row.get("source_title") or "",
        "url": row.get("source_url") or "",
        "snippet": snippet,
        "year": None,
        "authors": [],
        "journal": "",
    }


def _source_from_citation(citation: Citation) -> dict:
    authors = citation.authors if isinstance(citation.authors, list) else []
    return {
        "title": citation.title,
        "url": citation.url,
        "snippet": citation.journal or "",
        "year": citation.year or None,
        "authors": [a for a in authors if isinstance(a, str)][:10],
        "journal": citation.journal,
    }


class CitationGraphView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        # A JSON ARRAY body has no .get — 400, not 500.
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
        if len(text.split()) < MIN_TEXT_WORDS:
            return Response(
                {
                    "error": (
                        f"Text must be at least {MIN_TEXT_WORDS} words for "
                        "claim extraction."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(text) > MAX_TEXT_CHARS:
            return Response(
                {
                    "error": (
                        f"Text too long. Maximum is {MAX_TEXT_CHARS:,} "
                        "characters."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        style = request.data.get("style", "apa")
        if not isinstance(style, str) or style.lower() not in VALID_STYLES:
            style = "apa"
        else:
            style = style.lower()

        # --- Sources part 1: the user's stored citations (owner-scoped) ---
        raw_ids = request.data.get("citation_ids", [])
        citations = []
        if raw_ids is not None:
            if not isinstance(raw_ids, list):
                return Response(
                    {"error": "citation_ids must be a list."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            ids = [
                i for i in raw_ids[:MAX_CITATION_IDS]
                if isinstance(i, int) and not isinstance(i, bool)
            ]
            if ids:
                citations = list(
                    Citation.objects.filter(
                        user=request.user, id__in=ids
                    ).order_by("-created_at")[:MAX_SOURCES]
                )

        # --- Sources part 2: a scan's matches (ownership-checked) --------
        raw_scan = request.data.get("scan_id")
        match_rows = []
        if raw_scan is not None:
            if not isinstance(raw_scan, int) or isinstance(raw_scan, bool):
                return Response(
                    {"error": "scan_id must be an integer."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            scan = PlagiarismScan.objects.filter(
                id=raw_scan, user=request.user
            ).first()
            if scan is None:
                return Response(
                    {"error": "Scan not found"},
                    status=status.HTTP_404_NOT_FOUND,
                )
            if scan.status not in DEFENSIBLE_STATUSES:
                return Response(
                    {"error": "This scan has no results to graph yet."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            match_rows = list(
                PlagiarismMatch.objects.filter(scan=scan)
                .order_by("-similarity_score", "id")
                .values(*MATCH_FIELDS)[:MAX_SOURCES]
            )

        sources = [_source_from_match(row) for row in match_rows]
        sources += [_source_from_citation(c) for c in citations]
        sources = sources[:MAX_SOURCES]

        # build_graph NEVER raises and always returns success=True
        # (LLM linking degrades to the deterministic heuristic).
        result = build_graph(text, sources, style=style)
        return Response(result, status=status.HTTP_200_OK)
