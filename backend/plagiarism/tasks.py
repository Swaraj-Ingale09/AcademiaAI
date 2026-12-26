import logging
from datetime import timedelta
from celery import shared_task
from django.db import transaction
from django.utils import timezone

logger = logging.getLogger("apps")


@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def run_plagiarism_scan(self, scan_id, text, user_id, document_name):
    from plagiarism.models import PlagiarismScan
    from services.scan_service import PlagiarismCheckService
    from accounts.models import User

    try:
        scan = PlagiarismScan.objects.get(id=scan_id)
    except PlagiarismScan.DoesNotExist:
        logger.error(f"Scan {scan_id} not found")
        return {"status": "error", "message": "Scan not found"}

    try:
        scan.status = "processing"
        scan.save(update_fields=["status"])

        user = User.objects.get(id=user_id)
        service = PlagiarismCheckService()
        completed_scan = service.run_scan(scan, text, user)

        user.add_storage(len(text.encode("utf-8")))

        logger.info(f"Scan {scan_id} completed for user {user_id}")
        return {
            "status": completed_scan.status,
            "scan_id": completed_scan.id,
            "overall_score": completed_scan.overall_score,
            "ai_generated_score": completed_scan.ai_generated_score,
        }
    except Exception as e:
        logger.error(f"Scan {scan_id} failed: {e}", exc_info=True)
        try:
            scan.status = "failed"
            scan.save(update_fields=["status"])
        except Exception:
            pass
        raise self.retry(exc=e)


@shared_task
def cleanup_old_scans():
    from plagiarism.models import PlagiarismScan

    cutoff = timezone.now() - timedelta(days=90)
    deleted, _ = PlagiarismScan.objects.filter(scanned_at__lt=cutoff).delete()
    logger.info(f"Cleaned up {deleted} old scans")
    return {"deleted": deleted}


@shared_task
def cleanup_old_rewrites():
    from plagiarism.models import RewriteHistory

    cutoff = timezone.now() - timedelta(days=90)
    deleted, _ = RewriteHistory.objects.filter(created_at__lt=cutoff).delete()
    logger.info(f"Cleaned up {deleted} old rewrite records")
    return {"deleted": deleted}


@shared_task
def reset_monthly_scan_counts():
    from accounts.models import User
    from django.db.models import F

    updated = User.objects.filter(is_premium=False).update(
        scans_this_month=0,
        monthly_reset_at=timezone.now(),
    )
    logger.info(f"Reset scan counts for {updated} users")
    return {"reset_count": updated}


@shared_task
def update_user_storage_stats():
    from accounts.models import User

    users = User.objects.all()
    stats = {"total_users": users.count(), "total_storage_used": 0, "premium_users": 0}
    for user in users:
        stats["total_storage_used"] += user.storage_used
        if user.is_premium:
            stats["premium_users"] += 1

    logger.info(
        f"Storage stats: {stats['total_users']} users, "
        f"{stats['total_storage_used'] / (1024*1024):.2f} MB used, "
        f"{stats['premium_users']} premium"
    )
    return stats
