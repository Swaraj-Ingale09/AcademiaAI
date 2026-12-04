import hashlib
import re
from functools import wraps
from django.core.cache import cache
from rest_framework.response import Response
from rest_framework import status


def get_client_ip(request):
    """Extract client IP from request."""
    x_forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded:
        return x_forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "0.0.0.0")


def cache_result(timeout=300, key_prefix=""):
    """Decorator to cache function results in Redis."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache_key = f"{key_prefix}:{hashlib.md5(str(args + tuple(kwargs.items())).encode()).hexdigest()}"
            result = cache.get(cache_key)
            if result is not None:
                return result
            result = func(*args, **kwargs)
            cache.set(cache_key, result, timeout)
            return result
        return wrapper
    return decorator


def split_sentences(text):
    """Split text into sentences."""
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    return [s.strip() for s in sentences if len(s.strip()) > 10]


def count_words(text):
    """Count words in text."""
    return len(text.split()) if text else 0


def clean_text(text):
    """Remove extra whitespace and normalize text."""
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def truncate_text(text, max_length=500):
    """Truncate text to max_length, adding ellipsis if needed."""
    if len(text) <= max_length:
        return text
    return text[:max_length].rsplit(' ', 1)[0] + '...'


def format_percentage(value, decimals=1):
    """Format a float as a percentage string."""
    return f"{value:.{decimals}f}%"


def success_response(data=None, message="Success", status_code=200):
    """Create a consistent success response."""
    response_data = {"error": False, "message": message}
    if data is not None:
        response_data["data"] = data
    return Response(response_data, status=status_code)


def error_response(message="Error", status_code=400, details=None):
    """Create a consistent error response."""
    response_data = {"error": True, "message": message, "status_code": status_code}
    if details:
        response_data["details"] = details
    return Response(response_data, status=status_code)
