from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = 'core'

    def ready(self):
        from django.conf import settings
        from config.startup_checks import run_startup_checks
        is_production = not settings.DEBUG
        run_startup_checks(is_production=is_production)
