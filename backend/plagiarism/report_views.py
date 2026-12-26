import logging

from django.http import HttpResponse
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from plagiarism.models import PlagiarismScan

logger = logging.getLogger("apps")


class ScanReportDownloadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, scan_id):
        try:
            scan = PlagiarismScan.objects.get(id=scan_id, user=request.user)
        except PlagiarismScan.DoesNotExist:
            return Response(
                {"error": "Scan not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        if scan.status not in ("completed", "degraded"):
            return Response(
                {"error": "Report is only available for completed scans"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            from services.report_generator import ScanReportGenerator

            generator = ScanReportGenerator()
            pdf_buffer = generator.generate_plagiarism_report(scan.id, request.user.id)

            response = HttpResponse(pdf_buffer.read(), content_type="application/pdf")
            safe_name = scan.document_name.replace(" ", "_")[:50]
            response["Content-Disposition"] = (
                f'attachment; filename="AcademiaAI_Report_{safe_name}.pdf"'
            )
            return response
        except Exception as e:
            logger.error(f"PDF generation failed for scan {scan_id}: {e}", exc_info=True)
            return Response(
                {"error": "Failed to generate report"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class ScanReportView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, scan_id):
        try:
            scan = PlagiarismScan.objects.select_related("user").prefetch_related(
                "matches", "ai_result"
            ).get(id=scan_id, user=request.user)
        except PlagiarismScan.DoesNotExist:
            return Response(
                {"error": "Scan not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        if scan.status not in ("completed", "degraded"):
            return Response(
                {"error": "Report is only available for completed scans"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        matches = scan.matches.all().order_by("-similarity_score")
        duration_s = scan.scan_duration_ms / 1000 if scan.scan_duration_ms else 0

        match_types = {}
        for m in matches:
            match_types[m.match_type] = match_types.get(m.match_type, 0) + 1

        avg_similarity = 0
        if matches:
            avg_similarity = sum(m.similarity_score for m in matches) / matches.count()

        ai_data = None
        if hasattr(scan, "ai_result"):
            ai = scan.ai_result
            ai_data = {
                "overall_score": ai.overall_score,
                "confidence": ai.confidence,
                "model_version": ai.model_version,
            }

        data = {
            "scan": {
                "id": scan.id,
                "document_name": scan.document_name,
                "status": scan.status,
                "scanned_at": scan.scanned_at.isoformat(),
                "scan_duration_seconds": round(duration_s, 2),
                "word_count": scan.word_count,
                "sentence_count": scan.sentence_count,
                "sources_searched": scan.sources_searched,
            },
            "scores": {
                "plagiarism": scan.overall_score,
                "ai_generated": scan.ai_generated_score,
                "risk_level": (
                    "low" if scan.overall_score < 15
                    else "moderate" if scan.overall_score < 40
                    else "high"
                ),
            },
            "summary": {
                "total_matches": matches.count(),
                "match_types": match_types,
                "average_similarity": round(avg_similarity, 1),
            },
            "ai_detection": ai_data,
            "matches": [
                {
                    "id": m.id,
                    "matched_text": m.matched_text[:500],
                    "source_url": m.source_url,
                    "source_title": m.source_title,
                    "similarity_score": m.similarity_score,
                    "match_type": m.match_type,
                    "engine": m.engine,
                    "confidence": m.confidence,
                    "position_start": m.position_start,
                    "position_end": m.position_end,
                }
                for m in matches[:100]
            ],
        }

        return Response(data)
