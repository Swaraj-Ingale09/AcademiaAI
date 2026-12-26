import os
import sys
import logging

logger = logging.getLogger('startup')

REQUIRED_ENV_VARS = [
    'SECRET_KEY',
    'JWT_SIGNING_KEY',
    'DATABASE_URL',
]

RECOMMENDED_ENV_VARS = [
    'GROQ_API_KEY',
    'REDIS_URL',
    'SENTRY_DSN',
    'ALLOWED_HOSTS',
    'CORS_ALLOWED_ORIGINS',
    'DEFAULT_FROM_EMAIL',
    'FRONTEND_URL',
]


def run_startup_checks(is_production: bool = False):
    errors = []
    warnings = []

    # Check required vars
    for var in REQUIRED_ENV_VARS:
        if not os.environ.get(var):
            errors.append(f'Missing required environment variable: {var}')

    # Check recommended vars
    for var in RECOMMENDED_ENV_VARS:
        if not os.environ.get(var):
            warnings.append(f'Missing recommended environment variable: {var}')

    # Check SECRET_KEY security
    secret = os.environ.get('SECRET_KEY', '')
    if secret in ('change-me', 'secret', 'django-insecure') or len(secret) < 32:
        if is_production:
            errors.append('SECRET_KEY is insecure or too short (min 32 chars in production)')
        else:
            warnings.append('SECRET_KEY appears insecure — use a strong random key in production')

    # Check GROQ_API_KEY format
    groq_key = os.environ.get('GROQ_API_KEY', '')
    if groq_key and not groq_key.startswith('gsk_'):
        warnings.append('GROQ_API_KEY does not look like a valid Groq key (should start with gsk_)')

    # Test database connection
    try:
        from django.db import connection
        connection.ensure_connection()
        logger.debug('Database connection: OK')
    except Exception as e:
        errors.append(f'Database connection failed: {e}')

    # Test Redis
    redis_url = os.environ.get('REDIS_URL', '')
    if redis_url:
        try:
            import redis
            r = redis.from_url(redis_url, socket_connect_timeout=3)
            r.ping()
            logger.debug('Redis connection: OK')
        except Exception as e:
            warnings.append(f'Redis connection failed: {e} (cache and sessions will fall back)')

    # Print results. In development a missing optional var or a stopped Redis
    # is the normal state — report warnings at DEBUG so every boot doesn't
    # spam the console. Real problems (errors) stay loud in both modes.
    report = logger.warning if is_production else logger.debug
    if warnings:
        for w in warnings:
            report(f'[STARTUP] WARNING: {w}')

    if errors:
        for e in errors:
            logger.critical(f'[STARTUP] CRITICAL: {e}')
        if is_production:
            logger.critical('[STARTUP] Aborting startup due to critical configuration errors')
            sys.exit(1)
        else:
            logger.error('[STARTUP] Errors found but continuing (development mode)')
    else:
        logger.debug('[STARTUP] All checks passed')

    return {'errors': errors, 'warnings': warnings}
