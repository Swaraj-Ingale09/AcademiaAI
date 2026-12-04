import logging
from datetime import timedelta
from django.core.cache import cache
from django.utils import timezone

from .models import User

logger = logging.getLogger("apps")
audit_logger = logging.getLogger("audit")

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 30
LOCKOUT_DURATION_SECONDS = LOCKOUT_DURATION_MINUTES * 60
FAILED_ATTEMPT_KEY_PREFIX = "failed_login:"
LOCKOUT_KEY_PREFIX = "lockout:"
LOCKOUT_TS_KEY_PREFIX = "lockout_ts:"


def _normalize_identifier(identifier: str) -> str:
    """Normalize identifier to lowercase to prevent lockout bypass via case variation.
    
    CRITICAL SECURITY FIX: Was missing! Attackers could bypass account lockout
    by using user@example.com vs USER@EXAMPLE.COM as different cache keys.
    """
    return identifier.lower()


def _get_failed_attempt_key(identifier: str) -> str:
    return f"{FAILED_ATTEMPT_KEY_PREFIX}{_normalize_identifier(identifier)}"


def _get_lockout_key(identifier: str) -> str:
    return f"{LOCKOUT_KEY_PREFIX}{_normalize_identifier(identifier)}"


def _get_lockout_ts_key(identifier: str) -> str:
    return f"{LOCKOUT_TS_KEY_PREFIX}{_normalize_identifier(identifier)}"


def is_locked_out(identifier: str) -> bool:
    """Check if an account is locked out."""
    return cache.get(_get_lockout_key(identifier)) is not None


def record_failed_attempt(identifier: str) -> int:
    """Record a failed login attempt. Returns total attempts."""
    key = _get_failed_attempt_key(identifier)
    attempts = cache.get(key, 0) + 1
    cache.set(key, attempts, LOCKOUT_DURATION_SECONDS)

    if attempts >= MAX_FAILED_ATTEMPTS:
        cache.set(_get_lockout_key(identifier), True, LOCKOUT_DURATION_SECONDS)
        cache.set(_get_lockout_ts_key(identifier), timezone.now().timestamp(), LOCKOUT_DURATION_SECONDS)
        audit_logger.warning(
            f"Account locked out: {identifier} after {attempts} failed attempts"
        )

    return attempts


def clear_failed_attempts(identifier: str):
    """Clear failed attempts on successful login."""
    cache.delete(_get_failed_attempt_key(identifier))
    cache.delete(_get_lockout_key(identifier))
    cache.delete(_get_lockout_ts_key(identifier))


def get_lockout_remaining(identifier: str) -> int:
    """Return remaining lockout seconds, or 0 if not locked."""
    if not is_locked_out(identifier):
        return 0

    ts = cache.get(_get_lockout_ts_key(identifier))
    if ts is None:
        return LOCKOUT_DURATION_SECONDS

    elapsed = int(timezone.now().timestamp() - ts)
    return max(0, LOCKOUT_DURATION_SECONDS - elapsed)
