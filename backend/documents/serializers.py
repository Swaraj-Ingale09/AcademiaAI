from rest_framework import serializers
from .models import Document, StandardsCheck, DocumentExport, Citation


class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = "__all__"
        read_only_fields = ["user", "word_count", "created_at", "updated_at"]


class StandardsCheckSerializer(serializers.ModelSerializer):
    class Meta:
        model = StandardsCheck
        fields = "__all__"
        read_only_fields = ["checked_at"]


class StandardsCheckRequestSerializer(serializers.Serializer):
    document_id = serializers.IntegerField()
    standard = serializers.ChoiceField(choices=[
        "ieee", "apa", "mla", "chicago", "harvard",
        "vancouver", "nature", "elsevier", "springer",
    ])


class DocumentExportSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentExport
        fields = "__all__"
        read_only_fields = ["created_at"]


class GenerateDocumentSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    doc_type = serializers.ChoiceField(choices=["report", "thesis", "proposal", "paper", "essay", "dissertation"])
    format_standard = serializers.ChoiceField(choices=[
        "ieee", "apa", "mla", "chicago", "harvard",
        "vancouver", "nature", "elsevier", "springer",
    ], default="ieee")
    topic = serializers.CharField()
    keywords = serializers.ListField(child=serializers.CharField(), required=False, default=[])
    references = serializers.ListField(child=serializers.CharField(), required=False, default=[])


class CitationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Citation
        fields = "__all__"
        read_only_fields = ["user", "verified", "formatted_citation", "created_at"]


class CitationCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=500, required=False, allow_blank=True)
    authors = serializers.ListField(child=serializers.CharField(), required=False, default=[])
    year = serializers.CharField(required=False, allow_blank=True)
    journal = serializers.CharField(required=False, allow_blank=True)
    volume = serializers.CharField(required=False, allow_blank=True)
    issue = serializers.CharField(required=False, allow_blank=True)
    pages = serializers.CharField(required=False, allow_blank=True)
    doi = serializers.CharField(required=False, allow_blank=True)
    url = serializers.URLField(required=False, allow_blank=True)
    publisher = serializers.CharField(required=False, allow_blank=True)
    citation_style = serializers.ChoiceField(choices=["apa", "mla", "chicago", "harvard", "ieee", "vancouver"], default="apa")
    document_id = serializers.IntegerField(required=False, allow_null=True)

    def validate(self, data):
        if not data.get("doi") and not data.get("title"):
            raise serializers.ValidationError("Either doi or title is required")
        return data
