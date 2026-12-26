import time
import uuid
import logging
from django.http import JsonResponse

logger = logging.getLogger("apps")


class RequestTrackingMiddleware:
    """Tracks request ID, timing, and logs all requests."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = str(uuid.uuid4())[:8]
        request.request_id = request_id

        start_time = time.time()

        response = self.get_response(request)

        duration_ms = round((time.time() - start_time) * 1000, 2)

        response["X-Request-ID"] = request_id
        response["X-Response-Time"] = f"{duration_ms}ms"

        if request.path.startswith("/api/"):
            # DEBUG on purpose: the access line goes to the rotating file only.
            # Logging every request at INFO made any client retry loop (or a
            # simple health poll) flood the terminal — Django's own
            # django.server logger already surfaces 4xx/5xx at WARNING.
            logger.debug(
                f"[{request_id}] {request.method} {request.path} "
                f"-> {response.status_code} ({duration_ms}ms)"
            )

        return response


class SecurityHeadersMiddleware:
    """Adds security headers to all responses."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        response["X-Content-Type-Options"] = "nosniff"
        response["X-Frame-Options"] = "DENY"
        response["X-XSS-Protection"] = "1; mode=block"
        response["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), payment=()"
        )

        return response


class RequestBodySizeMiddleware:
    """Limits request body size to prevent abuse."""

    MAX_SIZE_MB = 20

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        content_length = request.META.get("CONTENT_LENGTH", "")
        if content_length and content_length.isdigit():
            size_mb = int(content_length) / (1024 * 1024)
            if size_mb > self.MAX_SIZE_MB:
                return JsonResponse(
                    {"error": f"Request body too large. Maximum size is {self.MAX_SIZE_MB}MB."},
                    status=413,
                )
        return self.get_response(request)
