"""Application-wide constants for AcademiaAI."""


class ScanLimits:
    """Scan-related limits."""
    FREE_TIER_MONTHLY = 50
    PREMIUM_TIER_MONTHLY = -1  # Unlimited
    MAX_FILE_SIZE_MB = 20
    MAX_TEXT_LENGTH = 500000
    MAX_SENTENCES_TO_SCAN = 10
    SCAN_TIMEOUT_SECONDS = 30
    MAX_FAILURES_BEFORE_ABORT = 3
    MAX_MATCHES_RETURNED = 100


class StorageLimits:
    """Storage-related limits."""
    DEFAULT_LIMIT_BYTES = 1073741824  # 1GB
    PREMIUM_LIMIT_BYTES = 10737418240  # 10GB


class RateLimits:
    """Rate limiting constants."""
    MAX_FAILED_LOGIN_ATTEMPTS = 5
    LOCKOUT_DURATION_MINUTES = 30
    GROQ_MAX_RETRIES = 3
    GROQ_BASE_DELAY_SECONDS = 2
    SEMANTIC_SCHOLAR_MIN_INTERVAL_SECONDS = 4.0
    SEMANTIC_SCHOLAR_CIRCUIT_BREAKER_THRESHOLD = 3
    SEMANTIC_SCHOLAR_CIRCUIT_BREAKER_RESET_SECONDS = 300


class CacheTimeouts:
    """Cache timeout values in seconds."""
    EMAIL_VERIFICATION_MINUTES = 15
    PASSWORD_RESET_MINUTES = 15
    USER_STATS_SECONDS = 300
    CITATION_CACHE_SECONDS = 600


class DataRetention:
    """Data retention periods in days."""
    PLAGIARISM_SCANS = 90
    REWRITE_HISTORY = 60


class PasswordPolicy:
    """Password requirements."""
    MIN_LENGTH = 8
    MAX_LENGTH = 128


class AI:
    """AI detection constants."""
    MIN_WORDS_FOR_DETECTION = 20
    AI_PHRASE_THRESHOLD = 2
