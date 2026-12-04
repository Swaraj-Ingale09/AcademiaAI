from django.db import models
from django.conf import settings


class Document(models.Model):
    DOC_TYPES = [
        ("report", "Project Report"),
        ("thesis", "Thesis"),
        ("proposal", "Proposal"),
        ("paper", "Journal Paper"),
        ("essay", "Essay"),
        ("dissertation", "Dissertation"),
    ]

    FORMAT_STANDARDS = [
        ("ieee", "IEEE"),
        ("apa", "APA"),
        ("mla", "MLA"),
        ("chicago", "Chicago"),
        ("harvard", "Harvard"),
        ("vancouver", "Vancouver"),
        ("nature", "Nature"),
        ("elsevier", "Elsevier"),
        ("springer", "Springer"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="documents"
    )
    title = models.CharField(max_length=255)
    doc_type = models.CharField(max_length=20, choices=DOC_TYPES)
    format_standard = models.CharField(max_length=10, choices=FORMAT_STANDARDS, default="ieee")
    content = models.JSONField(default=dict)
    status = models.CharField(max_length=20, default="draft")
    word_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["user", "-updated_at"]),
            models.Index(fields=["doc_type"]),
            models.Index(fields=["format_standard"]),
        ]

    def __str__(self):
        return self.title


class StandardsCheck(models.Model):
    document = models.ForeignKey(
        Document, on_delete=models.CASCADE, related_name="standards_checks"
    )
    standard = models.CharField(max_length=10)
    passed = models.BooleanField(default=False)
    score = models.FloatField(default=0.0)
    issues = models.JSONField(default=list)
    checked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["document", "standard"]),
        ]

    def __str__(self):
        return f"{self.document.title} - {self.standard} - {'PASS' if self.passed else 'FAIL'}"


class DocumentExport(models.Model):
    EXPORT_FORMATS = [
        ("pdf", "PDF"),
        ("docx", "DOCX"),
        ("latex", "LaTeX"),
        ("md", "Markdown"),
        ("bib", "BibTeX"),
        ("ris", "RIS"),
    ]

    document = models.ForeignKey(
        Document, on_delete=models.CASCADE, related_name="exports"
    )
    export_format = models.CharField(max_length=10, choices=EXPORT_FORMATS)
    file = models.FileField(upload_to="exports/")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.document.title} - {self.export_format}"


class Citation(models.Model):
    """Stored citation for a document or user library."""

    CITATION_STYLES = [
        ("apa", "APA"),
        ("mla", "MLA"),
        ("chicago", "Chicago"),
        ("harvard", "Harvard"),
        ("ieee", "IEEE"),
        ("vancouver", "Vancouver"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="citations"
    )
    document = models.ForeignKey(
        Document, on_delete=models.CASCADE, related_name="citations", null=True, blank=True
    )
    doi = models.CharField(max_length=255, blank=True)
    title = models.CharField(max_length=500)
    authors = models.JSONField(default=list)
    year = models.CharField(max_length=10, blank=True)
    journal = models.CharField(max_length=500, blank=True)
    volume = models.CharField(max_length=50, blank=True)
    issue = models.CharField(max_length=50, blank=True)
    pages = models.CharField(max_length=50, blank=True)
    url = models.URLField(max_length=2048, blank=True)
    publisher = models.CharField(max_length=255, blank=True)
    citation_style = models.CharField(max_length=10, choices=CITATION_STYLES, default="apa")
    formatted_citation = models.TextField(blank=True)
    verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["doi"]),
        ]

    def __str__(self):
        return self.title
