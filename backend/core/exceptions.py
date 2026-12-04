import logging
import traceback
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

logger = logging.getLogger("apps")
audit_logger = logging.getLogger("audit")


def custom_exception_handler(exc, context):
    """Custom exception handler with consistent error format and request ID."""
    request = context.get("request")
    request_id = getattr(request, "request_id", "unknown") if request else "unknown"

    response = exception_handler(exc, context)

    if response is not None:
        error_data = {
            "error": True,
            "status_code": response.status_code,
            "message": _get_error_message(response),
            "request_id": request_id,
        }

        if isinstance(response.data, dict):
            error_data["details"] = response.data
        elif isinstance(response.data, list):
            error_data["details"] = {"errors": response.data}

        response.data = error_data
    else:
        logger.exception(f"[{request_id}] Unhandled exception: {exc}")
        response = Response(
            {
                "error": True,
                "status_code": 500,
                "message": "Internal server error",
                "request_id": request_id,
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    return response


def _get_error_message(response):
    """Extract a human-readable error message."""
    if isinstance(response.data, dict):
        if "detail" in response.data:
            return str(response.data["detail"])
        if "non_field_errors" in response.data:
            errors = response.data["non_field_errors"]
            if isinstance(errors, list):
                return str(errors[0])
            return str(errors)

    status_messages = {
        400: "Bad request",
        401: "Authentication required",
        403: "Permission denied",
        404: "Not found",
        405: "Method not allowed",
        429: "Rate limit exceeded. Please try again later.",
        500: "Internal server error",
    }

    return status_messages.get(response.status_code, "An error occurred")
