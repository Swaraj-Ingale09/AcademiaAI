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
from .pia_views import PredictIntegrityView
from .suggest_views import SafeSuggestView
from .benchmark_views import ScoreBenchmarkView
from .code_views import CodeSimilarityView
from .collab_views import (
    CollabContributeView,
    CollabSessionCreateView,
    CollabSessionListView,
    CollabSessionSnapshotView,
)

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
    # Predictive Integrity Analytics (predict before scanning)
    path("predict/", PredictIntegrityView.as_view(), name="integrity-predict"),
    # Ethical Safe-Suggest (verified writing improvements)
    path("suggest/", SafeSuggestView.as_view(), name="safe-suggest"),
    # Cross-institutional anonymous benchmarking (DP aggregates)
    path("benchmark/", ScoreBenchmarkView.as_view(), name="score-benchmark"),
    # AST-based code similarity (multimodal detection)
    path("code-similarity/", CodeSimilarityView.as_view(),
         name="code-similarity"),
    # Real-Time Collaboration (REST integrity engine)
    path("collab/sessions/", CollabSessionCreateView.as_view(),
         name="collab-session-create"),
    path("collab/sessions/list/", CollabSessionListView.as_view(),
         name="collab-session-list"),
    path("collab/sessions/<int:session_id>/",
         CollabSessionSnapshotView.as_view(), name="collab-session-snapshot"),
    path("collab/sessions/<int:session_id>/contribute/",
         CollabContributeView.as_view(), name="collab-contribute"),
    # AI Defense Assistant
    path("defense/<int:scan_id>/", DefenseAssistantView.as_view(), name="defense-assistant"),
    # Reports
    path("report/<int:scan_id>/", ScanReportView.as_view(), name="scan-report-json"),
    path("report/<int:scan_id>/download/", ScanReportDownloadView.as_view(), name="scan-report-download"),
]
