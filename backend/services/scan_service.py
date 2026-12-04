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

    def run_scan(self, text: str, user, document_name: str = "Untitled") -> PlagiarismScan:
        """Execute a full plagiarism and AI detection scan."""
        word_count = len(text.split())
        sentence_count = len(re.split(r'[.!?]+', text))

        scan = PlagiarismScan.objects.create(
            user=user,
            document_name=document_name,
            original_text=text,
            word_count=word_count,
            sentence_count=sentence_count,
            status="processing",
        )

        # Run plagiarism detection (can fail independently)
        plagiarism_result = {"overall_score": 0.0, "matches": [], "sources_searched": 0, "scan_duration_ms": 0}
        try:
            plagiarism_result = self.engine.scan(text, user)
            logger.info(f"Plagiarism scan done: score={plagiarism_result['overall_score']}, matches={len(plagiarism_result.get('matches', []))}")
        except Exception as e:
            logger.error(f"Plagiarism engine failed (continuing with AI detection): {e}")

        # Run AI detection (always works, no external API)
        ai_result = {"overall_score": 0.0, "confidence": 0.0, "paragraph_scores": [], "sentence_scores": [], "metrics": {}}
        try:
            ai_result = self.ai_detector.detect(text)
            logger.info(f"AI detection done: score={ai_result['overall_score']}")
        except Exception as e:
            logger.error(f"AI detector failed: {e}")

        # Save results
        with transaction.atomic():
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
            scan.status = "completed"
            scan.save()

        user.increment_scans()

        logger.info(
            f"Scan completed for user {user.id}: "
            f"plagiarism={scan.overall_score}%, ai={scan.ai_generated_score}%"
        )

        return scan
