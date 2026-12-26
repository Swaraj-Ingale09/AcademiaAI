import sys

from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = 'core'

    def ready(self):
        # Server-boot diagnostics only: skip them under pytest (every test
        # session re-ran them, spamming logs and opening DB connections).
        if "pytest" in sys.modules:
            return
        from django.conf import settings
        from config.startup_checks import run_startup_checks
        is_production = not settings.DEBUG
        run_startup_checks(is_production=is_production)
