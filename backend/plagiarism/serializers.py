from rest_framework import serializers
from .models import PlagiarismScan, PlagiarismMatch, RewriteHistory, GrammarCheck


class PlagiarismMatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlagiarismMatch
        fields = "__all__"


class PlagiarismScanSerializer(serializers.ModelSerializer):
    matches = PlagiarismMatchSerializer(many=True, read_only=True)

    class Meta:
        model = PlagiarismScan
        fields = "__all__"
        read_only_fields = ["user", "overall_score", "ai_generated_score", "word_count", "scanned_at"]


class PlagiarismCheckSerializer(serializers.Serializer):
    text = serializers.CharField(required=False)
    file = serializers.FileField(required=False)

    def validate(self, attrs):
        if not attrs.get("text") and not attrs.get("file"):
            raise serializers.ValidationError("Either text or file is required.")
        return attrs


class RewriteHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = RewriteHistory
        fields = "__all__"
        read_only_fields = ["user", "created_at"]


class GrammarCheckSerializer(serializers.ModelSerializer):
    class Meta:
        model = GrammarCheck
        fields = "__all__"
        read_only_fields = ["user", "created_at"]


class ParaphraseRequestSerializer(serializers.Serializer):
    text = serializers.CharField(min_length=10, max_length=50000)
    mode = serializers.ChoiceField(
        choices=[
            "standard", "fluency", "formal", "academic", "simplify",
            "creative", "expand", "shorten", "humanize", "custom",
        ],
        default="standard",
    )
    synonym_level = serializers.FloatField(min_value=0.0, max_value=1.0, default=0.5)
    freeze_words = serializers.ListField(
        child=serializers.CharField(), required=False, default=[]
    )
    custom_instruction = serializers.CharField(required=False, allow_blank=True, default="")


class GrammarCheckRequestSerializer(serializers.Serializer):
    text = serializers.CharField(min_length=10, max_length=50000)
    mode = serializers.ChoiceField(
        choices=["basic", "standard", "academic", "esl", "strict"],
        default="standard",
    )


class HumanizeRequestSerializer(serializers.Serializer):
    text = serializers.CharField(min_length=10, max_length=50000)
    mode = serializers.ChoiceField(
        choices=["standard", "aggressive", "academic"],
        default="standard",
    )
