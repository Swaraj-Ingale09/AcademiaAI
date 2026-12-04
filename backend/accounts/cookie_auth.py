from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from django.conf import settings


class CookieJWTAuthentication(JWTAuthentication):
    """
    Custom JWT authentication that reads access tokens from httpOnly cookies first,
    then falls back to the Authorization header for backwards compatibility.
    """

    def authenticate(self, request):
        cookie_name = getattr(settings, 'AUTH_COOKIE', 'access_token')
        raw_token = request.COOKIES.get(cookie_name)

        if raw_token is not None:
            try:
                validated_token = self.get_validated_token(raw_token)
                return self.get_user(validated_token), validated_token
            except (InvalidToken, TokenError):
                pass  # Fall through to Authorization header auth

        # Fallback to Authorization header
        return super().authenticate(request)
