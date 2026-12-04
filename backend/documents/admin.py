from django.contrib import admin
from .models import Document, StandardsCheck, DocumentExport, Citation


class StandardsCheckInline(admin.TabularInline):
    model = StandardsCheck
    extra = 0
    readonly_fields = ["standard", "passed", "score", "issues", "checked_at"]
    can_delete = False


class CitationInline(admin.TabularInline):
    model = Citation
    extra = 0
    readonly_fields = ["doi", "title", "authors", "year", "citation_style", "formatted_citation", "verified"]
    can_delete = False


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = [
        "id", "title", "user", "doc_type", "format_standard",
        "word_count", "status", "created_at", "updated_at",
    ]
    list_filter = ["doc_type", "format_standard", "status", "created_at"]
    search_fields = ["title", "user__email"]
    readonly_fields = ["user", "word_count", "created_at", "updated_at"]
    inlines = [StandardsCheckInline, CitationInline]
    date_hierarchy = "updated_at"


@admin.register(StandardsCheck)
class StandardsCheckAdmin(admin.ModelAdmin):
    list_display = ["id", "document", "standard", "passed", "score", "checked_at"]
    list_filter = ["standard", "passed", "checked_at"]
    readonly_fields = ["document", "standard", "passed", "score", "issues", "checked_at"]

    def has_add_permission(self, request):
        return False


@admin.register(DocumentExport)
class DocumentExportAdmin(admin.ModelAdmin):
    list_display = ["id", "document", "export_format", "created_at"]
    list_filter = ["export_format", "created_at"]
    readonly_fields = ["document", "export_format", "file", "created_at"]


@admin.register(Citation)
class CitationAdmin(admin.ModelAdmin):
    list_display = [
        "id", "title", "user", "doi", "year", "citation_style",
        "verified", "created_at",
    ]
    list_filter = ["citation_style", "verified", "created_at"]
    search_fields = ["title", "doi", "user__email"]
    readonly_fields = ["user", "formatted_citation", "verified", "created_at"]
