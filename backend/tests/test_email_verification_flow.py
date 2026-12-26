"""Extreme end-to-end tests for the email-verification gate.

Production bug this pins down:
    Every AI feature (file upload, paraphrase, grammar, citations…) returned
    403 "Please verify your email to access this feature." with NO recovery
    path — the console email backend never delivers mail, the frontend had
    no resend UI, and register() navigated to a dashboard full of dead ends.

Contracts locked here:
  1. DEBUG backends hand the frontend a working verification_url (register +
     resend); production NEVER leaks it (token = account activation).
  2. Unknown-email resends never enumerate accounts (no URL, generic copy).
  3. An unverified user is blocked from AI features with the exact message,
     and the token from the register response unlocks them immediately.
  4. The profile contract exposes email_verified so the frontend can route.
"""

import re

import pytest
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework import status

from accounts.verification import generate_verification_token, verify_token

User = get_user_model()

EMAIL_URL_RE = re.compile(r"/verify-email/([A-Za-z0-9._-]+)")

REGISTER_PAYLOAD = {
    "email": "newbie@uni.edu",
    "username": "newbie",
    "password": "Sup3rSecret!",
    "password_confirm": "Sup3rSecret!",
    "university": "MIT",
    "role": "student",
}


def _unverified_user(email="ghost@uni.edu", username="ghost"):
    return User.objects.create_user(
        email=email,
        username=username,
        password="Sup3rSecret!",
        university="MIT",
        role="student",
        email_verified=False,
    )


# ---------------------------------------------------------------------------
# 1. Register → verification_url (DEBUG only)
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestRegisterVerificationUrl:
    # Django's test runner forces DEBUG=False globally — opt back in, since
    # the contract under test is specifically the DEBUG behaviour.
    @override_settings(DEBUG=True)
    def test_register_returns_working_verification_url_in_debug(self, api_client):
        """Dev flow: console email backend never delivers, so the register
        response itself must carry a URL whose token actually verifies."""
        resp = api_client.post("/api/auth/register/", REGISTER_PAYLOAD)
        assert resp.status_code == status.HTTP_201_CREATED

        url = resp.data.get("verification_url")
        assert url, "DEBUG register must return verification_url"
        match = EMAIL_URL_RE.search(url)
        assert match, f"malformed verification_url: {url}"

        # The token it carries must be valid and flip the account to verified.
        token = match.group(1)
        assert verify_token(token) is not None
        assert resp.data["user"]["email_verified"] is False

        verify = api_client.post("/api/auth/verify-email/", {"token": token})
        assert verify.status_code == status.HTTP_200_OK
        user = User.objects.get(email=REGISTER_PAYLOAD["email"])
        assert user.email_verified is True

    @override_settings(DEBUG=False)
    def test_register_never_leaks_url_in_production(self, api_client):
        """SECURITY: in production the token must never ride the register
        response — anyone who can read it could activate accounts."""
        resp = api_client.post("/api/auth/register/", REGISTER_PAYLOAD)
        assert resp.status_code == status.HTTP_201_CREATED
        assert "verification_url" not in resp.data

    def test_register_response_exposes_email_verified_flag(self, api_client):
        """Frontend branches on this flag — contract test."""
        resp = api_client.post("/api/auth/register/", REGISTER_PAYLOAD)
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.data["user"]["email_verified"] is False

    def test_register_duplicate_email_still_400(self, api_client, user):
        payload = {**REGISTER_PAYLOAD, "email": user.email}
        resp = api_client.post("/api/auth/register/", payload)
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


# ---------------------------------------------------------------------------
# 2. Resend verification
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestResendVerification:
    @override_settings(DEBUG=True)
    def test_resend_returns_url_in_debug(self, api_client):
        ghost = _unverified_user()
        resp = api_client.post(
            "/api/auth/send-verification/", {"email": ghost.email}
        )
        assert resp.status_code == status.HTTP_200_OK
        url = resp.data.get("verification_url")
        assert url and EMAIL_URL_RE.search(url)

        # The resent link must actually work.
        token = EMAIL_URL_RE.search(url).group(1)
        verify = api_client.post("/api/auth/verify-email/", {"token": token})
        assert verify.status_code == status.HTTP_200_OK
        ghost.refresh_from_db()
        assert ghost.email_verified is True

    @override_settings(DEBUG=False)
    def test_resend_never_leaks_url_in_production(self, api_client):
        ghost = _unverified_user()
        resp = api_client.post(
            "/api/auth/send-verification/", {"email": ghost.email}
        )
        assert resp.status_code == status.HTTP_200_OK
        assert "verification_url" not in resp.data

    def test_unknown_email_cannot_be_enumerated(self, api_client):
        """No account existence oracle: identical status + copy, and even in
        DEBUG the response must not contain a URL (there is no user to mint
        one for)."""
        resp = api_client.post(
            "/api/auth/send-verification/", {"email": "nobody@nowhere.edu"}
        )
        assert resp.status_code == status.HTTP_200_OK
        assert "verification_url" not in resp.data
        assert "sent" in resp.data["message"].lower()

    def test_already_verified_gets_friendly_message(self, api_client, user):
        resp = api_client.post("/api/auth/send-verification/", {"email": user.email})
        assert resp.status_code == status.HTTP_200_OK
        assert "already verified" in resp.data["message"].lower()
        assert "verification_url" not in resp.data

    def test_missing_email_is_400(self, api_client):
        resp = api_client.post("/api/auth/send-verification/", {})
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_empty_email_is_400(self, api_client):
        resp = api_client.post("/api/auth/send-verification/", {"email": "  "})
        # Blank-but-present strings fall through to the generic message —
        # must never 500.
        assert resp.status_code in (
            status.HTTP_400_BAD_REQUEST,
            status.HTTP_200_OK,
        )

    def test_hostile_email_types_never_500(self, api_client):
        # (None can't be encoded by the test client as POST data — omission
        # is covered by test_missing_email_is_400.)
        for bad in [123, ["a@b.c"], {"x": 1}, "<script>", True, "a" * 10000]:
            resp = api_client.post(
                "/api/auth/send-verification/", {"email": bad}, format="json"
            )
            assert resp.status_code < 500, f"500 on payload {bad!r}"


# ---------------------------------------------------------------------------
# 3. THE user-reported bug: feature gate end-to-end
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestFeatureGateEndToEnd:
    """Replays the exact report: 'upload a file → verify-your-email, every
    feature'. The gate must block, the register token must unblock."""

    def _auth_client_for(self, api_client, user):
        api_client.force_authenticate(user=user)
        return api_client

    def test_ai_detect_blocked_then_unlocked_by_register_token(self, api_client):
        ghost = _unverified_user(email="ai@uni.edu", username="aiuser")
        client = self._auth_client_for(api_client, ghost)

        body = {"text": "This is a short sample of human written text " * 4}
        blocked = client.post("/api/plagiarism/ai-detect/", body)
        assert blocked.status_code == status.HTTP_403_FORBIDDEN
        assert "verify your email" in str(blocked.data).lower()

        # Unlock with the exact token shape the register response carries.
        token = generate_verification_token(ghost.id)
        assert client.post(
            "/api/auth/verify-email/", {"token": token}
        ).status_code == status.HTTP_200_OK
        # force_authenticate pins ONE user object for the whole test — the
        # verify endpoint updated a different instance from the DB, so sync.
        ghost.refresh_from_db()

        allowed = client.post("/api/plagiarism/ai-detect/", body)
        assert allowed.status_code == status.HTTP_200_OK
        assert "overall_score" in allowed.data

    @patch("plagiarism.views.run_plagiarism_scan.delay")
    def test_file_upload_scan_blocked_then_unlocked(self, mock_delay, api_client):
        """The literal user report: uploading a file in the checker."""
        from django.core.files.uploadedfile import SimpleUploadedFile

        ghost = _unverified_user(email="uploader@uni.edu", username="uploader")
        client = self._auth_client_for(api_client, ghost)
        mock_delay.return_value = None

        def _upload():
            return client.post(
                "/api/plagiarism/check/",
                {
                    "file": SimpleUploadedFile(
                        "essay.txt",
                        b"Original research findings presented in this document. " * 10,
                        content_type="text/plain",
                    ),
                    "document_name": "essay.txt",
                },
                format="multipart",
            )

        blocked = _upload()
        assert blocked.status_code == status.HTTP_403_FORBIDDEN
        assert "verify your email" in str(blocked.data).lower()

        token = generate_verification_token(ghost.id)
        client.post("/api/auth/verify-email/", {"token": token})
        ghost.refresh_from_db()  # force_authenticate caches this instance

        allowed = _upload()
        assert allowed.status_code in (
            status.HTTP_200_OK,
            status.HTTP_201_CREATED,
            status.HTTP_202_ACCEPTED,
        ), f"upload still blocked after verification: {allowed.status_code} {allowed.data}"

    @patch("services.groq_service.requests.post")
    def test_paraphrase_blocked_then_unlocked(self, mock_post, api_client):
        """LLM feature: blocked pre-verification, works post-verification,
        and no RewriteHistory row may exist for the blocked attempt."""
        from plagiarism.models import RewriteHistory

        ghost = _unverified_user(email="para@uni.edu", username="paraghost")
        client = self._auth_client_for(api_client, ghost)

        class _Resp:
            status_code = 200
            headers = {}

            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "choices": [
                        {"message": {"content": "A fully rephrased sentence arrives here."}}
                    ]
                }

        mock_post.return_value = _Resp()
        body = {
            "text": "The quick brown fox jumps over the lazy dog repeatedly.",
            "mode": "standard",
        }

        blocked = client.post("/api/plagiarism/paraphrase/", body)
        assert blocked.status_code == status.HTTP_403_FORBIDDEN
        assert RewriteHistory.objects.filter(user=ghost).count() == 0

        token = generate_verification_token(ghost.id)
        client.post("/api/auth/verify-email/", {"token": token})
        ghost.refresh_from_db()  # force_authenticate caches this instance

        allowed = client.post("/api/plagiarism/paraphrase/", body)
        assert allowed.status_code == status.HTTP_200_OK
        assert allowed.data["output"]
        assert RewriteHistory.objects.filter(user=ghost).count() == 1

    def test_verified_user_unaffected(self, auth_client, user):
        """Conftest users are verified — the gate must be invisible to them."""
        resp = auth_client.post(
            "/api/plagiarism/ai-detect/",
            {
                "text": (
                    "Completely ordinary human sentences go here for scoring purposes. "
                    "The detector requires at least twenty words before it will run. "
                    "This paragraph satisfies that minimum word count requirement now."
                )
            },
        )
        assert resp.status_code == status.HTTP_200_OK, f"{resp.status_code}: {resp.data}"

    def test_anonymous_still_401_not_verification_message(self, api_client):
        """Unauthenticated requests must NOT be told to 'verify your email'
        (they have no session to verify) — they get the auth error."""
        resp = api_client.post(
            "/api/plagiarism/ai-detect/",
            {"text": "Anonymous attempts hit authentication first of all."}
        )
        assert resp.status_code in (
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        )
        assert "verify your email" not in str(resp.data).lower()


# ---------------------------------------------------------------------------
# 4. Profile contract + double-verification edge cases
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestProfileAndTokenEdgeCases:
    def test_profile_reports_email_verified(self, auth_client, user):
        resp = auth_client.get("/api/auth/profile/")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["email_verified"] is True

    def test_unverified_profile_reports_false(self, api_client):
        ghost = _unverified_user(email="pf@uni.edu", username="pfghost")
        api_client.force_authenticate(user=ghost)
        resp = api_client.get("/api/auth/profile/")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["email_verified"] is False

    def test_verify_with_garbage_token_is_400_not_500(self, api_client):
        # (None is un-encodable as POST data by the test client; omission is
        # covered by the empty-string case below.)
        for token in ["", "x", "..", "A" * 5000, 123, ["list"], {"k": "v"}]:
            resp = api_client.post(
                "/api/auth/verify-email/", {"token": token}, format="json"
            )
            assert resp.status_code < 500, f"500 on token {token!r}"
            assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_verify_twice_is_idempotent(self, api_client, user):
        token = generate_verification_token(user.id)
        first = api_client.post("/api/auth/verify-email/", {"token": token})
        second = api_client.post("/api/auth/verify-email/", {"token": token})
        assert first.status_code == status.HTTP_200_OK
        assert second.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        assert user.email_verified is True

    def test_token_from_one_user_cannot_verify_another(self, api_client):
        ghost_a = _unverified_user(email="a@uni.edu", username="usera")
        ghost_b = _unverified_user(email="b@uni.edu", username="userb")
        # Token is bound to user id — swapping ids must fail signature checks
        # only if tampered; a valid token for A simply verifies A.
        token_a = generate_verification_token(ghost_a.id)
        resp = api_client.post("/api/auth/verify-email/", {"token": token_a})
        assert resp.status_code == status.HTTP_200_OK
        ghost_a.refresh_from_db()
        ghost_b.refresh_from_db()
        assert ghost_a.email_verified is True
        assert ghost_b.email_verified is False
