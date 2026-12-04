import os

# manage.py defaults DJANGO_SETTINGS_MODULE to "config.settings"
# Only load production if explicitly set to "config.settings.production"
env_module = os.environ.get("DJANGO_SETTINGS_MODULE", "config.settings")

if env_module == "config.settings.production":
    from config.settings.production import *
else:
    from config.settings.development import *
