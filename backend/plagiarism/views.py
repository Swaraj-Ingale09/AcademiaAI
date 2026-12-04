import logging
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import PlagiarismScan, PlagiarismMatch
from .serializers import PlagiarismScanSerializer, PlagiarismCheckSerializer
from .tasks import run_plagiarism_scan
from services.scan_service import PlagiarismCheckService
from core.permissions import IsEmailVerified

logger = logging.getLogger("apps")


class PlagiarismCheckView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerified]
    throttle_scope = "plagiarism_check"

    def post(self, request):
        if not request.user.can_scan:
            return Response(
                {"error": "Monthly scan limit reached. Upgrade to premium for unlimited scans."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = PlagiarismCheckSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        text = serializer.validated_data.get("text", "")
        uploaded_file = serializer.validated_data.get("file")

        if uploaded_file:
            MAX_FILE_SIZE_MB = 20
            file_size = uploaded_file.size
            if file_size > MAX_FILE_SIZE_MB * 1024 * 1024:
                return Response(
                    {"error": f"File too large. Maximum size is {MAX_FILE_SIZE_MB}MB."},
                    status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                )

            if not request.user.is_premium:
                if request.user.storage_used + file_size > request.user.storage_limit:
                    return Response(
                        {"error": "Storage limit exceeded. Upgrade to premium for more storage."},
                        status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    )

            try:
                # ── MIME-type validation via python-magic ────────────────────
                file_header = uploaded_file.read(2048)
                uploaded_file.seek(0)

                try:
                    import magic as libmagic
                    detected_mime = libmagic.from_buffer(file_header, mime=True)
                except (ImportError, Exception) as magic_err:
                    logger.warning(f"python-magic unavailable ({magic_err}), using extension fallback")
                    detected_mime = None

                ALLOWED_MIMES = {
                    "application/pdf": [".pdf"],
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
                    "application/msword": [".doc", ".docx"],
                    "text/plain": [".txt"],
                }

                file_name = uploaded_file.name.lower()

                if detected_mime is not None:
                    if detected_mime not in ALLOWED_MIMES:
                        logger.warning(
                            f"Blocked upload: name={file_name} mime={detected_mime} user={request.user.id}"
                        )
                        return Response(
                            {"error": "File type not allowed. Upload PDF, DOCX, DOC, or TXT only."},
                            status=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                        )
                    expected_exts = ALLOWED_MIMES[detected_mime]
                    if not any(file_name.endswith(ext) for ext in expected_exts):
                        logger.warning(
                            f"Extension/MIME mismatch: name={file_name} mime={detected_mime} user={request.user.id}"
                        )
                        return Response(
                            {"error": "File extension does not match actual file content."},
                            status=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                        )
                # ─────────────────────────────────────────────────────────────

                if file_name.endswith(".pdf"):
                    import pdfplumber
                    with pdfplumber.open(uploaded_file) as pdf:
                        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
                elif file_name.endswith((".docx", ".doc")):
                    from docx import Document
                    doc = Document(uploaded_file)
                    text = "\n".join(para.text for para in doc.paragraphs)
                elif file_name.endswith(".txt"):
                    text = uploaded_file.read().decode("utf-8", errors="ignore")
                else:
                    return Response(
                        {"error": "Unsupported file format. Use PDF, DOCX, or TXT."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            except Exception as e:
                logger.error(f"File extraction failed: {e}", exc_info=True)
                return Response(
                    {"error": "Failed to extract text from file. The file may be corrupted or password-protected."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if not text.strip():
            return Response(
                {"error": "No text to scan"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(text) > 500000:
            return Response(
                {"error": "Text too long. Maximum is 500,000 characters."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        document_name = request.data.get("document_name", "Untitled Document")

        try:
            from django.db import transaction
            with transaction.atomic():
                scan = PlagiarismScan.objects.create(
                    user=request.user,
                    document_name=document_name,
                    original_text=text,
                    word_count=len(text.split()),
                    status="pending",
                )
                request.user.increment_scans()

            run_plagiarism_scan.delay(scan.id, text, request.user.id, document_name)

            return Response(
                {"scan_id": scan.id, "status": "pending", "message": "Scan submitted for processing"},
                status=status.HTTP_202_ACCEPTED,
            )
        except Exception as e:
            logger.error(f"Scan failed for user {request.user.id}: {e}", exc_info=True)
            return Response(
                {"error": f"Scan failed: {str(e)[:200]}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class PlagiarismHistoryView(generics.ListAPIView):
    serializer_class = PlagiarismScanSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return PlagiarismScan.objects.filter(user=self.request.user).prefetch_related(
            "matches"
        )


class PlagiarismDetailView(generics.RetrieveAPIView):
    serializer_class = PlagiarismScanSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return PlagiarismScan.objects.filter(user=self.request.user).prefetch_related(
            "matches", "ai_result"
        )


class ScanStatusView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, scan_id):
        try:
            scan = PlagiarismScan.objects.get(id=scan_id, user=request.user)
        except PlagiarismScan.DoesNotExist:
            return Response(
                {"error": "Scan not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        data = {
            "id": scan.id,
            "status": scan.status,
            "document_name": scan.document_name,
            "overall_score": scan.overall_score,
            "ai_generated_score": scan.ai_generated_score,
            "word_count": scan.word_count,
            "sources_searched": scan.sources_searched,
            "scan_duration_ms": scan.scan_duration_ms,
            "scanned_at": scan.scanned_at,
        }

        if scan.status == "completed":
            data["matches_count"] = scan.matches.count()
            data["ai_result"] = None
            if hasattr(scan, "ai_result"):
                ai = scan.ai_result
                data["ai_result"] = {
                    "overall_score": ai.overall_score,
                    "confidence": ai.confidence,
                }

        return Response(data)
