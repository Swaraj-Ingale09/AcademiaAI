import logging
from datetime import timedelta

from django.utils import timezone

logger = logging.getLogger("apps")

RETENTION_PERIODS = {
    "scans": 90,
    "audit_logs": 90,
    "documents": 180,
    "rewrite_history": 90,
    "grammar_checks": 90,
}


class DataRetentionService:

    @classmethod
    def cleanup_expired_data(cls):
        results = {}

        from plagiarism.models import PlagiarismScan, RewriteHistory, GrammarCheck
        from core.audit import AuditLog
        from documents.models import Document, DocumentExport, StandardsCheck

        now = timezone.now()

        scans_cutoff = now - timedelta(days=RETENTION_PERIODS["scans"])
        deleted, _ = PlagiarismScan.objects.filter(scanned_at__lt=scans_cutoff).delete()
        results["scans"] = deleted

        audit_cutoff = now - timedelta(days=RETENTION_PERIODS["audit_logs"])
        deleted, _ = AuditLog.objects.filter(created_at__lt=audit_cutoff).delete()
        results["audit_logs"] = deleted

        docs_cutoff = now - timedelta(days=RETENTION_PERIODS["documents"])
        deleted, _ = Document.objects.filter(updated_at__lt=docs_cutoff).delete()
        results["documents"] = deleted

        rewrite_cutoff = now - timedelta(days=RETENTION_PERIODS["rewrite_history"])
        deleted, _ = RewriteHistory.objects.filter(created_at__lt=rewrite_cutoff).delete()
        results["rewrite_history"] = deleted

        grammar_cutoff = now - timedelta(days=RETENTION_PERIODS["grammar_checks"])
        deleted, _ = GrammarCheck.objects.filter(created_at__lt=grammar_cutoff).delete()
        results["grammar_checks"] = deleted

        logger.info(f"Data retention cleanup completed: {results}")
        return results

    @classmethod
    def get_retention_stats(cls):
        from plagiarism.models import PlagiarismScan, RewriteHistory, GrammarCheck
        from core.audit import AuditLog
        from documents.models import Document

        now = timezone.now()
        stats = {}

        scans_cutoff = now - timedelta(days=RETENTION_PERIODS["scans"])
        stats["scans"] = {
            "count": PlagiarismScan.objects.filter(scanned_at__lt=scans_cutoff).count(),
            "retention_days": RETENTION_PERIODS["scans"],
        }

        audit_cutoff = now - timedelta(days=RETENTION_PERIODS["audit_logs"])
        stats["audit_logs"] = {
            "count": AuditLog.objects.filter(created_at__lt=audit_cutoff).count(),
            "retention_days": RETENTION_PERIODS["audit_logs"],
        }

        docs_cutoff = now - timedelta(days=RETENTION_PERIODS["documents"])
        stats["documents"] = {
            "count": Document.objects.filter(updated_at__lt=docs_cutoff).count(),
            "retention_days": RETENTION_PERIODS["documents"],
        }

        rewrite_cutoff = now - timedelta(days=RETENTION_PERIODS["rewrite_history"])
        stats["rewrite_history"] = {
            "count": RewriteHistory.objects.filter(created_at__lt=rewrite_cutoff).count(),
            "retention_days": RETENTION_PERIODS["rewrite_history"],
        }

        grammar_cutoff = now - timedelta(days=RETENTION_PERIODS["grammar_checks"])
        stats["grammar_checks"] = {
            "count": GrammarCheck.objects.filter(created_at__lt=grammar_cutoff).count(),
            "retention_days": RETENTION_PERIODS["grammar_checks"],
        }

        return stats
