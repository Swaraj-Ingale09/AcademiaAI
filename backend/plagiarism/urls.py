from django.urls import path
from .views import PlagiarismCheckView, PlagiarismHistoryView, PlagiarismDetailView, ScanStatusView
from .fixer_views import (
    ParaphraseView,
    GrammarCheckView,
    RewriteHistoryView,
    GrammarCheckHistoryView,
    HumanizeView,
    AIDetectView,
)
from .report_views import ScanReportView, ScanReportDownloadView
from .defense_views import DefenseAssistantView

urlpatterns = [
    path("check/", PlagiarismCheckView.as_view(), name="plagiarism-check"),
    path("status/<int:scan_id>/", ScanStatusView.as_view(), name="scan-status"),
    path("history/", PlagiarismHistoryView.as_view(), name="plagiarism-history"),
    path("<int:pk>/", PlagiarismDetailView.as_view(), name="plagiarism-detail"),
    # Fixer endpoints
    path("paraphrase/", ParaphraseView.as_view(), name="paraphrase"),
    path("grammar/", GrammarCheckView.as_view(), name="grammar-check"),
    path("grammar-checks/", GrammarCheckHistoryView.as_view(), name="grammar-check-history"),
    path("rewrite-history/", RewriteHistoryView.as_view(), name="rewrite-history"),
    path("humanize/", HumanizeView.as_view(), name="humanize"),
    # AI Detection
    path("ai-detect/", AIDetectView.as_view(), name="ai-detect"),
    # AI Defense Assistant
    path("defense/<int:scan_id>/", DefenseAssistantView.as_view(), name="defense-assistant"),
    # Reports
    path("report/<int:scan_id>/", ScanReportView.as_view(), name="scan-report-json"),
    path("report/<int:scan_id>/download/", ScanReportDownloadView.as_view(), name="scan-report-download"),
]
