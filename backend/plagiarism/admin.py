from django.contrib import admin
from .models import PlagiarismScan, PlagiarismMatch, AIScanResult, RewriteHistory, GrammarCheck


class PlagiarismMatchInline(admin.TabularInline):
    model = PlagiarismMatch
    extra = 0
    readonly_fields = ["matched_text", "source_url", "source_title", "similarity_score", "match_type", "engine"]
    can_delete = False


class AIScanResultInline(admin.StackedInline):
    model = AIScanResult
    extra = 0
    readonly_fields = ["overall_score", "confidence", "paragraph_scores", "sentence_scores", "metrics", "model_version"]
    can_delete = False


@admin.register(PlagiarismScan)
class PlagiarismScanAdmin(admin.ModelAdmin):
    list_display = [
        "id", "document_name", "user", "overall_score",
        "ai_generated_score", "word_count", "status",
        "sources_searched", "scanned_at",
    ]
    list_filter = ["status", "scanned_at"]
    search_fields = ["document_name", "user__email"]
    readonly_fields = [
        "user", "original_text", "overall_score", "ai_generated_score",
        "word_count", "sentence_count", "scan_duration_ms", "sources_searched", "scanned_at",
    ]
    inlines = [PlagiarismMatchInline, AIScanResultInline]
    date_hierarchy = "scanned_at"

    def has_add_permission(self, request):
        return False


@admin.register(RewriteHistory)
class RewriteHistoryAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "mode", "change_percentage", "original_word_count", "rewritten_word_count", "created_at"]
    list_filter = ["mode", "created_at"]
    search_fields = ["user__email", "original_text"]
    readonly_fields = [
        "user", "original_text", "rewritten_text", "mode",
        "original_word_count", "rewritten_word_count", "change_percentage",
        "duration_ms", "created_at",
    ]
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False


@admin.register(GrammarCheck)
class GrammarCheckAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "mode", "score", "issue_count", "created_at"]
    list_filter = ["mode", "created_at"]
    search_fields = ["user__email"]
    readonly_fields = [
        "user", "text", "corrected_text", "issues", "score",
        "mode", "issue_count", "duration_ms", "created_at",
    ]
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False
