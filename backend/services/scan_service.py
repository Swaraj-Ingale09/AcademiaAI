import re
import logging
from django.db import transaction
from plagiarism.models import PlagiarismScan, PlagiarismMatch, AIScanResult
from services.plagiarism_engine import PlagiarismEngine
from ml.ai_detector import AIDetector

logger = logging.getLogger("apps")


class PlagiarismCheckService:
    """Orchestrates plagiarism checking and AI detection."""

    def __init__(self):
        self.engine = PlagiarismEngine()
        self.ai_detector = AIDetector()

    def run_scan(self, scan: PlagiarismScan, text: str, user) -> PlagiarismScan:
        """Execute a full plagiarism and AI detection scan on an EXISTING scan row.

        The scan row is created once by the API view (which owns quota
        accounting). This method only updates it — never creates a second row
        and never re-increments the user's scan quota.
        """
        word_count = len(text.split())
        sentence_count = len([s for s in re.split(r"[.!?]+", text) if s.strip()])

        scan.word_count = word_count
        scan.sentence_count = sentence_count
        scan.status = "processing"
        scan.save(update_fields=["word_count", "sentence_count", "status"])

        # Run plagiarism detection (can fail independently)
        plagiarism_error = None
        plagiarism_result = {
            "overall_score": 0.0,
            "matches": [],
            "sources_searched": 0,
            "scan_duration_ms": 0,
        }
        try:
            plagiarism_result = self.engine.scan(text, user)
            logger.info(
                f"Plagiarism scan done: score={plagiarism_result['overall_score']}, "
                f"matches={len(plagiarism_result.get('matches', []))}"
            )
        except Exception as e:
            plagiarism_error = str(e)[:300]
            logger.error(f"Plagiarism engine failed (continuing with AI detection): {e}")

        # Run AI detection (always works, no external API)
        ai_error = None
        ai_result = {
            "overall_score": 0.0,
            "confidence": 0.0,
            "paragraph_scores": [],
            "sentence_scores": [],
            "metrics": {},
        }
        try:
            ai_result = self.ai_detector.detect(text)
            logger.info(f"AI detection done: score={ai_result['overall_score']}")
        except Exception as e:
            ai_error = str(e)[:300]
            logger.error(f"AI detector failed: {e}")

        # Save results
        with transaction.atomic():
            # Clear any stale matches from a retry before writing fresh ones.
            scan.matches.all().delete()

            matches_to_create = []
            for match_data in plagiarism_result.get("matches", []):
                matches_to_create.append(PlagiarismMatch(
                    scan=scan,
                    matched_text=match_data["matched_text"],
                    source_url=match_data.get("source_url", ""),
                    source_title=match_data.get("source_title", ""),
                    source_snippet=match_data.get("source_snippet", ""),
                    similarity_score=match_data["similarity_score"],
                    match_type=match_data["match_type"],
                    position_start=match_data["position_start"],
                    position_end=match_data["position_end"],
                    confidence=match_data.get("confidence", 0.85),
                    engine=match_data.get("engine", "combined"),
                ))
            if matches_to_create:
                PlagiarismMatch.objects.bulk_create(matches_to_create)

            # AIScanResult is one-to-one with scan; retry-safe replace.
            AIScanResult.objects.filter(scan=scan).delete()
            AIScanResult.objects.create(
                scan=scan,
                overall_score=ai_result["overall_score"],
                confidence=ai_result["confidence"],
                paragraph_scores=ai_result["paragraph_scores"],
                sentence_scores=ai_result["sentence_scores"],
                metrics=ai_result["metrics"],
            )

            scan.overall_score = plagiarism_result["overall_score"]
            scan.ai_generated_score = ai_result["overall_score"]
            scan.sources_searched = plagiarism_result.get("sources_searched", 0)
            scan.scan_duration_ms = plagiarism_result.get("scan_duration_ms", 0)

            # Never report a crashed/timed-out engine as "0% clean".
            if plagiarism_error and ai_error:
                scan.status = "failed"
            elif plagiarism_error:
                scan.status = "degraded"
            else:
                scan.status = "completed"

            scan.save()

        logger.info(
            f"Scan {scan.id} finished with status={scan.status} for user {user.id}: "
            f"plagiarism={scan.overall_score}%, ai={scan.ai_generated_score}%"
            + (f" [plagiarism_error={plagiarism_error}]" if plagiarism_error else "")
        )

        return scan
