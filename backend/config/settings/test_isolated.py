"""Isolated test settings — separate test database name.

Why this exists: pytest-django creates ``test_<NAME>`` from the default
database. When two pytest sessions run at the same time (a background
regression plus a foreground feature run), both fight over the SAME test
database and fail with DuplicateDatabase / ObjectInUse.

Run an isolated session with::

    python -m pytest tests/ --ds=config.settings.test_isolated

The default (pytest.ini) behaviour is unchanged.
"""

from .development import *  # noqa: F401,F403

_base = DATABASES["default"]  # noqa: F405
DATABASES = {
    **DATABASES,  # noqa: F405
    "default": {
        **_base,
        "TEST": {
            **(_base.get("TEST") or {}),
            "NAME": "test_academiaai_isolated",
        },
    },
}
