from django.urls import path
from .views import (
    DocumentListCreateView,
    DocumentDetailView,
    StandardsCheckView,
    GenerateDocumentView,
    CitationCreateView,
    CitationListView,
    CitationVerifyView,
    CitationSearchView,
)
from .graph_views import CitationGraphView

urlpatterns = [
    path("", DocumentListCreateView.as_view(), name="document-list"),
    path("<int:pk>/", DocumentDetailView.as_view(), name="document-detail"),
    path("check-format/", StandardsCheckView.as_view(), name="standards-check"),
    path("generate/", GenerateDocumentView.as_view(), name="generate-document"),
    # Citations
    path("citations/", CitationListView.as_view(), name="citation-list"),
    path("citations/create/", CitationCreateView.as_view(), name="citation-create"),
    path("citations/verify/", CitationVerifyView.as_view(), name="citation-verify"),
    path("citations/search/", CitationSearchView.as_view(), name="citation-search"),
    # Citation Graph Builder
    path("citation-graph/", CitationGraphView.as_view(), name="citation-graph"),
]
