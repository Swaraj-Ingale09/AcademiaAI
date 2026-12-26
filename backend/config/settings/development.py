from config.settings.base import *

DEBUG = True
ALLOWED_HOSTS = ["*"]
CORS_ALLOW_ALL_ORIGINS = True

# Dev DB connections are per-request: runserver is threaded, and a request
# storm with CONN_MAX_AGE=60 exhausts Postgres ("too many clients already").
# Connection pinning is a production-pooling concern only.
DATABASES["default"]["CONN_MAX_AGE"] = 0

# No broker in local dev (Redis usually isn't running) — run Celery tasks
# inline so /api/plagiarism/check/ works instead of 500ing. Tests rely on
# this too (they mock `.delay` and assert rollback-on-dispatch-failure).
# Set CELERY_TASK_ALWAYS_EAGER=False in .env when running a real worker.
CELERY_TASK_ALWAYS_EAGER = env.bool("CELERY_TASK_ALWAYS_EAGER", default=True)

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

SECURE_SSL_REDIRECT = False
SECURE_HSTS_SECONDS = 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
