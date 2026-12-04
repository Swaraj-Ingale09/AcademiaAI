import logging
import os
from celery import Celery
from celery.schedules import crontab

logger = logging.getLogger("apps")

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

app = Celery("academiaai")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

# Periodic tasks
app.conf.beat_schedule = {
    "cleanup-expired-scans": {
        "task": "plagiarism.tasks.cleanup_old_scans",
        "schedule": crontab(hour=3, minute=0),
    },
    "cleanup-expired-rewrite-history": {
        "task": "plagiarism.tasks.cleanup_old_rewrites",
        "schedule": crontab(hour=3, minute=30),
    },
    "reset-monthly-scan-counts": {
        "task": "plagiarism.tasks.reset_monthly_scan_counts",
        "schedule": crontab(day_of_month=1, hour=0, minute=0),
    },
    "update-storage-stats": {
        "task": "plagiarism.tasks.update_user_storage_stats",
        "schedule": crontab(hour=4, minute=0),  # Daily at 4 AM
    },
}


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    logger.debug(f"Request: {self.request!r}")
