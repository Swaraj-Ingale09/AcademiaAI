from rest_framework import serializers
from .models import PlagiarismScan, PlagiarismMatch, RewriteHistory, GrammarCheck


class PlagiarismMatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlagiarismMatch
        fields = [
            "id", "matched_text", "source_url", "source_title", "source_snippet",
            "similarity_score", "match_type", "position_start", "position_end",
            "confidence", "engine",
        ]


class PlagiarismScanSerializer(serializers.ModelSerializer):
    """Detail serializer.

    Excludes ``original_text`` (up to 500k chars per row) — list endpoints were
    shipping entire documents with every history entry. Fetch the body via the
    report endpoint instead.

    ``scan_id`` / ``created_at`` are aliases the frontend contract depends on.
    """

    matches = PlagiarismMatchSerializer(many=True, read_only=True)
    scan_id = serializers.IntegerField(source="id", read_only=True)
    created_at = serializers.DateTimeField(source="scanned_at", read_only=True)
    matches_count = serializers.SerializerMethodField()

    class Meta:
        model = PlagiarismScan
        exclude = ["original_text"]
        read_only_fields = [
            "user", "overall_score", "ai_generated_score", "word_count",
            "sentence_count", "scanned_at",
        ]

    def get_matches_count(self, obj) -> int:
        return len(obj.matches.all())


class PlagiarismScanListSerializer(PlagiarismScanSerializer):
    """History list: no matches array, no document body."""

    class Meta(PlagiarismScanSerializer.Meta):
        exclude = ["original_text"]
        read_only_fields = PlagiarismScanSerializer.Meta.read_only_fields

    def get_matches_count(self, obj) -> int:
        # History view annotates ``_matches_count`` (single COUNT query) —
        # use it when present; otherwise fall back to the prefetched relation
        # (detail view still prefetches "matches" for the array itself).
        annotated = getattr(obj, "_matches_count", None)
        if annotated is not None:
            return annotated
        return len(obj.matches.all())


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
