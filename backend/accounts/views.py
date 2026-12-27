from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from django.contrib.auth import authenticate, get_user_model
from django.utils import timezone
from django.template.loader import render_to_string
from django.core.mail import EmailMultiAlternatives
from django.conf import settings
from .serializers import RegisterSerializer, UserSerializer, CustomTokenObtainSerializer
from .lockout import is_locked_out, record_failed_attempt, clear_failed_attempts, get_lockout_remaining
from .verification import (
    build_verification_url,
    send_verification_email,
    verify_token,
)
from .models import PasswordResetToken
from plagiarism.models import PlagiarismScan, RewriteHistory, GrammarCheck
from core.audit import log_action
from documents.models import Document
import logging

logger = logging.getLogger(__name__)
audit_logger = logging.getLogger("audit")

User = get_user_model()


def _set_auth_cookies(response, access_token, refresh_token=None):
    """Set httpOnly JWT cookies on a response object."""
    secure = getattr(settings, 'AUTH_COOKIE_SECURE', True)
    http_only = getattr(settings, 'AUTH_COOKIE_HTTP_ONLY', True)
    samesite = getattr(settings, 'AUTH_COOKIE_SAMESITE', 'Lax')
    max_age = getattr(settings, 'AUTH_COOKIE_MAX_AGE', 7 * 24 * 60 * 60)

    response.set_cookie(
        key=settings.AUTH_COOKIE,
        value=access_token,
        max_age=60 * 15,  # 15 minutes — matches ACCESS_TOKEN_LIFETIME
        secure=secure,
        httponly=http_only,
        samesite=samesite,
        path='/',
    )
    if refresh_token:
        response.set_cookie(
            key=settings.AUTH_COOKIE_REFRESH,
            value=refresh_token,
            max_age=max_age,
            secure=secure,
            httponly=http_only,
            samesite=samesite,
            path='/api/auth/token/refresh/',  # Restrict refresh cookie to the refresh endpoint
        )
    return response


def _clean_str(value) -> str:
    """Coerce request payload values to a stripped string.

    Non-string payloads (list/dict/int/None) become '' so hostile input hits
    the 400 validation branch instead of crashing ``.strip()``/the ORM → 500.
    """
    return value.strip() if isinstance(value, str) else ""


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    throttle_scope = "burst"

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            logger.error(f"Registration validation error: {serializer.errors}")
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            user = serializer.save()
            token = send_verification_email(user)
            # Admin console: the register event (with IP/user-agent) is what
            # the activity stream shows for new signups.
            log_action(
                user=user, action="register", resource_type="auth", request=request
            )

            refresh = RefreshToken.for_user(user)
            payload = {
                "user": UserSerializer(user).data,
                "tokens": {
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                },
                "message": "Account created. Please check your email for verification.",
            }
            # Development convenience: the console email backend only prints the
            # link to the server log, so hand the frontend the same URL directly.
            # NEVER enabled in production — the token would be exposed to anyone
            # able to read the register response.
            if settings.DEBUG:
                payload["verification_url"] = build_verification_url(token)

            response = Response(payload, status=status.HTTP_201_CREATED)
            # Set httpOnly cookies for cookie-based auth (tokens also in body for backwards compat)
            _set_auth_cookies(response, str(refresh.access_token), str(refresh))
            return response
        except Exception as e:
            logger.error(f"Registration creation error: {str(e)}", exc_info=True)
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainSerializer
    throttle_scope = "auth"

    def post(self, request, *args, **kwargs):
        email = request.data.get("email", "")

        if is_locked_out(email):
            remaining = get_lockout_remaining(email)
            minutes = remaining // 60
            return Response(
                {
                    "error": True,
                    "message": f"Account locked due to too many failed attempts. Try again in {minutes} minute(s).",
                    "locked_out": True,
                    "retry_after_seconds": remaining,
                },
                status=status.HTTP_423_LOCKED,
            )

        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except (InvalidToken, TokenError, AuthenticationFailed):
            attempts = record_failed_attempt(email)
            remaining = 5 - attempts
            if remaining <= 0:
                remaining_lockout = get_lockout_remaining(email)
                return Response(
                    {
                        "error": True,
                        "message": f"Account locked due to too many failed attempts. Try again in {remaining_lockout // 60} minute(s).",
                        "locked_out": True,
                        "retry_after_seconds": remaining_lockout,
                    },
                    status=status.HTTP_423_LOCKED,
                )
            # Security signal for the admin console: failed logins carry the
            # client IP + user agent, so credential-stuffing is visible.
            log_action(
                user=User.objects.filter(email__iexact=email).first(),
                action="login_failed",
                resource_type="auth",
                request=request,
                details={"email": email},
            )
            return Response(
                {
                    "error": True,
                    "message": f"Invalid credentials. {remaining} attempt(s) remaining before lockout.",
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        clear_failed_attempts(email)
        user = serializer.user
        # Admin console: successful logins land in the activity stream with
        # their client IP + user agent.
        log_action(user=user, action="login", resource_type="auth", request=request)
        refresh = RefreshToken.for_user(user)
        response = Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
            },
            status=status.HTTP_200_OK,
        )
        # Set httpOnly cookies (tokens also in body for backwards compat during transition)
        _set_auth_cookies(response, str(refresh.access_token), str(refresh))
        return response


class CookieTokenRefreshView(TokenRefreshView):
    """
    Token refresh view that reads the refresh token from the httpOnly cookie and
    sets a new access token cookie. Falls back to request body for backwards compat.
    """

    # Own throttle scope: without it refresh fell under the 30/min anon rate
    # and a single stale session produced 429 storms.
    throttle_scope = "token_refresh"

    @staticmethod
    def _clear_auth_cookies(response):
        """Dead/expired refresh credential: clear BOTH auth cookies so the
        browser stops re-sending a value that can only ever fail — that stale
        cookie was the engine of the profile→refresh→reload request loop.

        Only 4xx credential errors qualify: 429 (throttle) and 5xx are
        transient and must never wipe a live session."""
        if not (400 <= response.status_code < 500) or response.status_code == 429:
            return
        response.delete_cookie(
            settings.AUTH_COOKIE,
            path='/',
            samesite=getattr(settings, 'AUTH_COOKIE_SAMESITE', 'Lax'),
        )
        response.delete_cookie(
            settings.AUTH_COOKIE_REFRESH,
            path='/api/auth/token/refresh/',
            samesite=getattr(settings, 'AUTH_COOKIE_SAMESITE', 'Lax'),
        )

    def handle_exception(self, exc):
        # simplejwt RAISES InvalidToken/TokenError instead of returning 400 —
        # DRF's dispatch catches that before post() ever gets a response, so
        # clearing here is what actually covers the dead-session path (and
        # throttling/parse errors, which also raise).
        response = super().handle_exception(exc)
        if response is not None:
            self._clear_auth_cookies(response)
        return response

    def post(self, request, *args, **kwargs):
        # Inject cookie refresh token into request data if not already provided
        cookie_refresh = request.COOKIES.get(getattr(settings, 'AUTH_COOKIE_REFRESH', 'refresh_token'))
        if cookie_refresh and not request.data.get('refresh'):
            # Mutable copy so we can inject the cookie value
            data = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
            data['refresh'] = cookie_refresh
            request._full_data = data

        response = super().post(request, *args, **kwargs)

        if response.status_code == 200:
            new_access = response.data.get('access')
            new_refresh = response.data.get('refresh')  # present when ROTATE_REFRESH_TOKENS=True
            if new_access:
                _set_auth_cookies(response, new_access, new_refresh)
        else:
            self._clear_auth_cookies(response)

        return response


class LogoutView(APIView):
    """
    Logout view — blacklists the refresh token, clears both auth cookies,
    and removes localStorage tokens on the client side.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        response = Response({'message': 'Logged out successfully'})

        # Blacklist the refresh token before clearing cookies
        refresh_token = (
            request.COOKIES.get(getattr(settings, 'AUTH_COOKIE_REFRESH', 'refresh_token'))
            or request.data.get('refresh')
        )
        if refresh_token:
            try:
                from rest_framework_simplejwt.tokens import RefreshToken as RT
                RT(refresh_token).blacklist()
            except Exception:
                pass  # Already invalid or blacklisting not enabled — still clear cookies

        response.delete_cookie(
            settings.AUTH_COOKIE,
            path='/',
            samesite=getattr(settings, 'AUTH_COOKIE_SAMESITE', 'Lax'),
        )
        response.delete_cookie(
            settings.AUTH_COOKIE_REFRESH,
            path='/api/auth/token/refresh/',
            samesite=getattr(settings, 'AUTH_COOKIE_SAMESITE', 'Lax'),
        )
        return response


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        old_password = request.data.get("old_password", "")
        new_password = request.data.get("new_password", "")

        if not old_password or not new_password:
            return Response(
                {"error": "Both old_password and new_password are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not request.user.check_password(old_password):
            return Response(
                {"error": "Current password is incorrect"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(new_password) < 8:
            return Response(
                {"error": "Password must be at least 8 characters"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if old_password == new_password:
            return Response(
                {"error": "New password must be different from current password"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        request.user.set_password(new_password)
        request.user.save()

        log_action(
            user=request.user, action="password_change", resource_type="auth", request=request
        )

        from rest_framework_simplejwt.tokens import RefreshToken
        RefreshToken.for_user(request.user)

        return Response({"message": "Password changed successfully. Please log in again."})


class UserStatsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user

        return Response(
            {
                "total_scans": PlagiarismScan.objects.filter(user=user).count(),
                "total_rewrites": RewriteHistory.objects.filter(user=user).count(),
                "total_grammar_checks": GrammarCheck.objects.filter(user=user).count(),
                "total_documents": Document.objects.filter(user=user).count(),
                "scans_this_month": user.scans_this_month,
                "scans_limit": user.scans_limit,
                "storage_used_mb": user.storage_used_mb,
                "storage_limit_mb": user.storage_limit_mb,
                "is_premium": user.is_premium,
                "email_verified": user.email_verified,
            }
        )


class ActivityView(APIView):
    """Merged, lean activity feed for the personal dashboard.

    The per-feature history endpoints ship full text bodies (original and
    rewritten text, every grammar issue) — correct for their own pages, but
    a dashboard feed would transfer megabytes to render five rows. This
    returns summary + expandable detail only, latest N per feature, merged
    and sorted by recency.
    """

    permission_classes = [permissions.IsAuthenticated]
    PER_FEATURE = 8
    LIMIT = 24

    def get(self, request):
        from django.db.models import Count

        user = request.user
        items = []

        scans = (
            PlagiarismScan.objects.filter(user=user)
            .annotate(_mc=Count("matches"))
            .order_by("-scanned_at")[: self.PER_FEATURE]
        )
        for s in scans:
            items.append(
                {
                    "kind": "scan",
                    "id": s.id,
                    "title": s.document_name or "Untitled scan",
                    "created_at": s.scanned_at,
                    "score": round(s.overall_score, 1),
                    "status": s.status,
                    "detail": {
                        "ai_generated_score": round(s.ai_generated_score, 1),
                        "word_count": s.word_count,
                        "sentence_count": s.sentence_count,
                        "sources_searched": s.sources_searched,
                        "scan_duration_ms": s.scan_duration_ms,
                        "matches_count": s._mc,
                    },
                }
            )

        rewrites = RewriteHistory.objects.filter(user=user).order_by("-created_at")[
            : self.PER_FEATURE
        ]
        for r in rewrites:
            mode = r.mode or "standard"
            items.append(
                {
                    "kind": "humanize" if mode == "humanize" else "paraphrase",
                    "id": r.id,
                    "title": f"{mode.capitalize()} rewrite",
                    "created_at": r.created_at,
                    "score": round(r.change_percentage, 0),
                    "status": "completed",
                    "detail": {
                        "mode": mode,
                        "original_word_count": r.original_word_count,
                        "rewritten_word_count": r.rewritten_word_count,
                        "duration_ms": r.duration_ms,
                    },
                }
            )

        checks = GrammarCheck.objects.filter(user=user).order_by("-created_at")[
            : self.PER_FEATURE
        ]
        for g in checks:
            items.append(
                {
                    "kind": "grammar",
                    "id": g.id,
                    "title": f"Grammar check · {g.mode or 'standard'}",
                    "created_at": g.created_at,
                    "score": round(g.score, 1),
                    "status": "completed",
                    "detail": {
                        "issue_count": g.issue_count,
                        "mode": g.mode,
                        "duration_ms": g.duration_ms,
                    },
                }
            )

        docs = Document.objects.filter(user=user).order_by("-created_at")[
            : self.PER_FEATURE
        ]
        for d in docs:
            items.append(
                {
                    "kind": "document",
                    "id": d.id,
                    "title": d.title or "Untitled document",
                    "created_at": d.created_at,
                    "score": None,
                    "status": d.status,
                    "detail": {
                        "doc_type": d.doc_type,
                        "format_standard": d.format_standard,
                        "word_count": d.word_count,
                    },
                }
            )

        items.sort(key=lambda i: i["created_at"] or timezone.now(), reverse=True)
        # created_at is a datetime — serialisable by DRF's JSON renderer as ISO
        for i in items:
            i["created_at"] = i["created_at"].isoformat() if i["created_at"] else None

        return Response({"results": items[: self.LIMIT]})


class SendVerificationView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = request.data.get("email", "")
        # Hostile payloads (lists/dicts/ints) must 400, never reach the ORM
        # where they raise ValueError → 500.
        if not isinstance(email, str) or not email.strip():
            return Response(
                {"error": "Email is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        email = email.strip()

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response(
                {"message": "If an account with that email exists, a verification link has been sent."},
                status=status.HTTP_200_OK,
            )

        if user.email_verified:
            return Response(
                {"message": "Email is already verified"},
                status=status.HTTP_200_OK,
            )

        token = send_verification_email(user)
        payload = {"message": "Verification link sent to your email"}
        # Same DEBUG-only convenience as RegisterView: the console email
        # backend means dev users otherwise never see the link at all.
        if settings.DEBUG:
            payload["verification_url"] = build_verification_url(token)
        return Response(payload, status=status.HTTP_200_OK)


class VerifyEmailView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        token = request.data.get("token", "")
        # Only strings can be tokens — ints/lists would crash itsdangerous
        # inside verify_token() with an uncaught TypeError → 500.
        if not isinstance(token, str) or not token:
            return Response(
                {"error": "Token is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_id = verify_token(token)
        if user_id is None:
            return Response(
                {"error": "Invalid or expired verification token"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response(
                {"error": "Invalid verification token"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if user.email_verified:
            return Response(
                {"message": "Email is already verified"},
                status=status.HTTP_200_OK,
            )

        user.email_verified = True
        user.email_verified_at = timezone.now()
        user.save(update_fields=["email_verified", "email_verified_at"])

        log_action(user=user, action="email_verify", resource_type="auth", request=request)
        audit_logger.info(f"Email verified for {user.email}")
        return Response({"message": "Email verified successfully"}, status=status.HTTP_200_OK)


class SendPasswordResetView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = _clean_str(request.data.get("email", ""))
        if not email:
            return Response(
                {"error": "Email is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response(
                {"success": True, "message": "If an account with that email exists, a reset code has been sent."},
                status=status.HTTP_200_OK,
            )

        PasswordResetToken.objects.filter(user=user, is_used=False).delete()

        token = PasswordResetToken.generate_token()
        expires_at = timezone.now() + timezone.timedelta(minutes=15)

        reset_token = PasswordResetToken.objects.create(
            user=user, email=email, token=token, expires_at=expires_at
        )

        context = {
            "username": user.username,
            "reset_code": token,
            "app_name": "AcademiaAI",
        }
        subject = "AcademiaAI — Password Reset Code"
        text_body = f"Your password reset code is: {token}. Expires in 15 minutes."
        html_body = render_to_string("emails/password_reset.html", context)

        try:
            msg = EmailMultiAlternatives(
                subject,
                text_body,
                settings.DEFAULT_FROM_EMAIL,
                [email],
            )
            msg.attach_alternative(html_body, "text/html")
            msg.send(fail_silently=False)
            audit_logger.info(f"Password reset code sent to {email}")
            return Response(
                {"success": True, "message": "Password reset code sent"},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            logger.error(f"Failed to send password reset email to {email}: {e}")
            reset_token.delete()
            return Response(
                {"error": "Failed to send email. Please try again."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class VerifyPasswordResetCodeView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = _clean_str(request.data.get("email", ""))
        token = _clean_str(request.data.get("token", ""))

        if not email or not token:
            return Response(
                {"error": "Email and token are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response(
                {"error": "User not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            reset_token = PasswordResetToken.objects.get(
                user=user, email=email, token=token
            )
        except PasswordResetToken.DoesNotExist:
            return Response(
                {"error": "Invalid reset code"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not reset_token.is_valid():
            if reset_token.attempts >= 5:
                return Response(
                    {"error": "Too many attempts. Request a new reset code."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            elif timezone.now() > reset_token.expires_at:
                return Response(
                    {"error": "Reset code has expired. Request a new one."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            else:
                return Response(
                    {"error": "This code has already been used"},
                    status=status.HTTP_403_FORBIDDEN,
                )

        return Response(
            {"success": True, "message": "Code verified", "email": email},
            status=status.HTTP_200_OK,
        )


class CompletePasswordResetView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = _clean_str(request.data.get("email", ""))
        token = _clean_str(request.data.get("token", ""))
        new_password = request.data.get("new_password", "")

        if not all([email, token, new_password]):
            return Response(
                {"error": "Email, token, and new_password are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(new_password) < 8:
            return Response(
                {"error": "Password must be at least 8 characters long"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response(
                {"error": "User not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            reset_token = PasswordResetToken.objects.get(
                user=user, email=email, token=token
            )
        except PasswordResetToken.DoesNotExist:
            return Response(
                {"error": "Invalid reset code"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not reset_token.is_valid():
            reset_token.increment_attempts()
            if reset_token.attempts >= 5:
                return Response(
                    {"error": "Too many attempts. Request a new reset code."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            return Response(
                {"error": "Invalid or expired reset code"},
                status=status.HTTP_403_FORBIDDEN,
            )

        user.set_password(new_password)
        user.save(update_fields=["password"])

        reset_token.mark_used()

        log_action(
            user=user, action="password_reset", resource_type="auth", request=request
        )
        audit_logger.info(f"Password reset completed for {user.email}")
        return Response(
            {"success": True, "message": "Password has been reset successfully."},
            status=status.HTTP_200_OK,
        )
