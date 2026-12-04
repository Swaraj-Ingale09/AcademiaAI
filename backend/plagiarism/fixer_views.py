import logging
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import RewriteHistory, GrammarCheck
from .serializers import (
    RewriteHistorySerializer,
    GrammarCheckSerializer,
    ParaphraseRequestSerializer,
    GrammarCheckRequestSerializer,
    HumanizeRequestSerializer,
)
from services.groq_service import rewrite_text, check_grammar, humanize_text
from core.permissions import IsEmailVerified

logger = logging.getLogger("apps")


class ParaphraseView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerified]
    throttle_scope = "paraphrase"

    def post(self, request):
        serializer = ParaphraseRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        result = rewrite_text(
            text=data["text"],
            mode=data["mode"],
            options={
                "synonym_level": data["synonym_level"],
                "freeze_words": data["freeze_words"],
                "custom_instruction": data.get("custom_instruction", ""),
            },
        )

        if not result["success"]:
            return Response(
                {"error": result.get("error", "Paraphrasing failed")},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        history = RewriteHistory.objects.create(
            user=request.user,
            original_text=data["text"],
            rewritten_text=result["rewritten_text"],
            mode=data["mode"],
            original_word_count=result["original_length"],
            rewritten_word_count=result["rewritten_length"],
            change_percentage=result["change_percentage"],
            duration_ms=result["duration_ms"],
        )

        return Response({
            "id": history.id,
            "output": result["rewritten_text"],
            "original_word_count": result["original_length"],
            "rewritten_word_count": result["rewritten_length"],
            "change_percentage": result["change_percentage"],
            "mode": data["mode"],
            "duration_ms": result["duration_ms"],
        })


class GrammarCheckView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerified]
    throttle_scope = "grammar_check"

    def post(self, request):
        serializer = GrammarCheckRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        result = check_grammar(text=data["text"], mode=data["mode"])

        if not result["success"]:
            return Response(
                {"error": result.get("error", "Grammar check failed")},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        history = GrammarCheck.objects.create(
            user=request.user,
            text=data["text"],
            corrected_text=result["corrected_text"],
            issues=result["issues"],
            score=result["score"],
            mode=data["mode"],
            issue_count=result["issue_count"],
            duration_ms=result["duration_ms"],
        )

        return Response({
            "id": history.id,
            "output": result["corrected_text"],
            "corrected_text": result["corrected_text"],
            "issues": result["issues"],
            "score": result["score"],
            "issue_count": result["issue_count"],
            "mode": data["mode"],
            "duration_ms": result["duration_ms"],
        })


class HumanizeView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsEmailVerified]
    throttle_scope = "paraphrase"

    def post(self, request):
        serializer = HumanizeRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        result = humanize_text(text=data["text"], mode=data["mode"])

        if not result["success"]:
            return Response(
                {"error": result.get("error", "Humanization failed")},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response({
            "output": result["humanized_text"],
            "original_word_count": result["original_length"],
            "humanized_word_count": result["humanized_length"],
            "mode": data["mode"],
            "duration_ms": result["duration_ms"],
        })


class RewriteHistoryView(generics.ListAPIView):
    serializer_class = RewriteHistorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return RewriteHistory.objects.filter(user=self.request.user)[:50]


class GrammarCheckHistoryView(generics.ListAPIView):
    serializer_class = GrammarCheckSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return GrammarCheck.objects.filter(user=self.request.user)[:50]


class AIDetectView(APIView):
    """Standalone AI detection endpoint."""
    permission_classes = [permissions.IsAuthenticated, IsEmailVerified]

    def post(self, request):
        text = request.data.get("text", "")
        if not text or len(text.split()) < 20:
            return Response(
                {"error": "Text must be at least 20 words for reliable AI detection"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        from ml.ai_detector import AIDetector
        detector = AIDetector()
        result = detector.detect(text)

        return Response({
            "overall_score": result["overall_score"],
            "confidence": result["confidence"],
            "is_ai": result["is_ai"],
            "verdict": "AI-Generated" if result["is_ai"] else "Human-Written",
            "paragraph_scores": result["paragraph_scores"],
            "sentence_scores": result["sentence_scores"],
            "metrics": result["metrics"],
        })
