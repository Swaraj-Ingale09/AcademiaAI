import logging
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from .models import User

logger = logging.getLogger("apps")
audit_logger = logging.getLogger("audit")


def _get_serializer() -> URLSafeTimedSerializer:
    secret_key = getattr(settings, "SECRET_KEY", None)
    return URLSafeTimedSerializer(secret_key)


def generate_verification_token(user_id: int) -> str:
    serializer = _get_serializer()
    return serializer.dumps(user_id, salt="email-verification")


def build_verification_url(token: str) -> str:
    """Frontend URL that completes email verification for ``token``."""
    return f"{settings.FRONTEND_URL}/verify-email/{token}"


def verify_token(token: str) -> int | None:
    serializer = _get_serializer()
    try:
        user_id = serializer.loads(
            token,
            salt="email-verification",
            max_age=86400,
        )
        return user_id
    except (BadSignature, SignatureExpired):
        return None


def send_verification_email(user: User) -> str:
    token = generate_verification_token(user.id)
    verification_url = f"{settings.FRONTEND_URL}/verify-email/{token}"

    context = {
        "username": user.username or user.email.split("@")[0],
        "verification_url": verification_url,
        "app_name": "AcademiaAI",
    }

    subject = "Verify your AcademiaAI email address"
    text_body = f"Hi {context['username']}, verify your email: {verification_url}"
    html_body = render_to_string("emails/verify_email.html", context)

    email = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[user.email],
    )
    email.attach_alternative(html_body, "text/html")

    try:
        email.send(fail_silently=False)
        audit_logger.info(f"Verification email sent to {user.email}")
    except Exception as e:
        logger.error(f"Failed to send verification email to {user.email}: {e}")

    return token
