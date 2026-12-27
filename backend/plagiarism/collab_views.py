"""Real-Time Collaboration endpoints (plan feature #6).

REST integrity engine (this project has no Django Channels/WebSocket
infrastructure — verified against requirements.txt), designed to be
WS-frontable later: the snapshot payload IS the canonical state a
WebSocket push would emit.

Routes (all under /api/plagiarism/collab/):
  POST   sessions/                    — create a session (join code)
  GET    sessions/list/               — list my sessions
  GET    sessions/<id>/               — live snapshot (poll this)
  POST   sessions/<id>/contribute/    — append attributed text

Membership rule: reading requires membership (creator or contributor);
contributing requires membership OR the session's join code — a wrong
code and a missing session return byte-identical 404s so session ids
cannot be probed. Unlike the fixer endpoints there is no LLM anywhere in
this module: every computation is offline, so throttles are generous
(``collab`` for writes, ``collab_poll`` for snapshot reads).

Isolation note: own module (mirroring ``defense_views.py``) so
concurrent edits to ``views.py`` in other sessions cannot conflict.
"""

import logging
import secrets
import string

from django.db import transaction
from django.db.models import Count, Max
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsEmailVerified
from services.collab import (
    POLLING,
    analyze,
    validate_contribution,
    word_count,
)

from .collab_models import CollabContribution, CollabSession

logger = logging.getLogger("apps")

MAX_TITLE_CHARS = 200
MAX_CONTRIBUTION_CHARS = 20_000
MAX_TOTAL_CHARS = 200_000
MAX_CONTRIBUTIONS = 500
MAX_SESSIONS_PER_USER = 100
JOIN_CODE_LENGTH = 6
JOIN_CODE_ALPHABET = string.ascii_uppercase + string.digits


def _iso(value):
    return value.isoformat() if value is not None else None


def _session_payload(session) -> dict:
    return {
        "id": session.id,
        "title": session.title,
        "join_code": session.join_code,
        "created_by": session.created_by_id,
        "created_at": _iso(session.created_at),
        "updated_at": _iso(session.updated_at),
        "contribution_count": getattr(session, "contribution_count", 0),
    }


def _is_member(session, user) -> bool:
    if user is None or not user.is_authenticated:
        return False
    if session.created_by_id == user.id:
        return True
    return session.contributions.filter(user=user).exists()


def _generate_join_code() -> str:
    return "".join(secrets.choice(JOIN_CODE_ALPHABET)
                   for _ in range(JOIN_CODE_LENGTH))


def _username_cache(user_ids) -> dict:
    from django.contrib.auth import get_user_model
    ids = {uid for uid in user_ids if uid is not None}
    if not ids:
        return {}
    rows = get_user_model().objects.filter(id__in=ids).values_list(
        "id", "username"
    )
    return dict(rows)


def _snapshot(session, contributions=None):
    if contributions is None:
        contributions = list(
            session.contributions.select_related("user").order_by(
                "sequence", "id"
            )
        )
    usernames = _username_cache(
        [c.user_id for c in contributions] + [session.created_by_id]
    )

    def username_for(user_id):
        return usernames.get(user_id, f"user-{user_id}")

    return analyze(session, contributions, username_for)


class CollabSessionCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerified]
    throttle_scope = "collab"

    def post(self, request):
        # A JSON ARRAY body has no .get — it must 400, not 500.
        if not hasattr(request.data, "get"):
            return Response(
                {"error": "Request body must be a JSON object."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        title = request.data.get("title", "Untitled collaboration")
        if not isinstance(title, str):
            return Response(
                {"error": "title must be a string."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        title = title.strip() or "Untitled collaboration"
        if len(title) > MAX_TITLE_CHARS:
            return Response(
                {"error": (
                    f"title must be at most {MAX_TITLE_CHARS} characters."
                )},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if CollabSession.objects.filter(
            created_by=request.user
        ).count() >= MAX_SESSIONS_PER_USER:
            return Response(
                {"error": (
                    f"You already have {MAX_SESSIONS_PER_USER} "
                    "collaboration sessions."
                )},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Unique join code (collisions are astronomically rare but
        # must never surface as a 500).
        session = None
        for _ in range(10):
            code = _generate_join_code()
            if not CollabSession.objects.filter(join_code=code).exists():
                session = CollabSession.objects.create(
                    title=title, created_by=request.user, join_code=code
                )
                break
        if session is None:  # pragma: no cover - 10 collisions
            return Response(
                {"error": "Could not allocate a join code, retry."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            {
                "success": True,
                "session": _session_payload(session),
                "polling": dict(POLLING),
            },
            status=status.HTTP_200_OK,
        )


class CollabSessionListView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerified]
    throttle_scope = "collab_poll"

    def get(self, request):
        sessions = (
            CollabSession.objects.filter(created_by=request.user)
            .annotate(
                contribution_count=Count("contributions"),
            )
            .order_by("-updated_at")[:200]
        )
        return Response(
            {
                "success": True,
                "sessions": [_session_payload(s) for s in sessions],
            },
            status=status.HTTP_200_OK,
        )


class CollabSessionSnapshotView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerified]
    throttle_scope = "collab_poll"

    def get(self, request, session_id):
        session = CollabSession.objects.filter(id=session_id).first()
        # Non-member and missing must be indistinguishable (404).
        if session is None or not _is_member(session, request.user):
            return Response(
                {"error": "Session not found"},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(_snapshot(session), status=status.HTTP_200_OK)


class CollabContributeView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerified]
    throttle_scope = "collab"

    def post(self, request, session_id):
        if not hasattr(request.data, "get"):
            return Response(
                {"error": "Request body must be a JSON object."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        session = CollabSession.objects.filter(id=session_id).first()
        member = session is not None and _is_member(session, request.user)
        if session is None or not member:
            # Joining requires the invite code; a wrong code and a
            # missing session return identical 404s (no probing).
            supplied = request.data.get("join_code")
            code_ok = (
                isinstance(supplied, str)
                and session is not None
                and supplied.strip().upper() == session.join_code
            )
            if not code_ok:
                return Response(
                    {"error": "Session not found"},
                    status=status.HTTP_404_NOT_FOUND,
                )

        text = request.data.get("text")
        # The document is capped at MAX_TOTAL_CHARS (200k) by this very
        # check, so reading the stored texts to measure it is bounded.
        stored = list(session.contributions.values_list("text", flat=True))
        error = validate_contribution(
            text,
            total_chars=sum(len(t or "") for t in stored),
            contribution_count=len(stored),
            max_chars=MAX_CONTRIBUTION_CHARS,
            max_total_chars=MAX_TOTAL_CHARS,
            max_contributions=MAX_CONTRIBUTIONS,
        )
        if error:
            return Response(
                {"error": error}, status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
            next_sequence = (
                session.contributions.aggregate(m=Max("sequence"))["m"]
            )
            if next_sequence is None:
                next_sequence = 0
            else:
                next_sequence += 1
            CollabContribution.objects.create(
                session=session,
                user=request.user,
                text=text,
                word_count=word_count(text),
                sequence=next_sequence,
            )
            session.save(update_fields=["updated_at"])

        return Response(_snapshot(session), status=status.HTTP_200_OK)
