from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)
from core.views import health_check, metrics_view, WritingAnalysisView, DocumentCompareView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    # Unauthenticated uptime monitors probe /health (no /api prefix, often
    # without the trailing slash) every 30s — without these aliases each hit
    # was a 404 WARNING in the console.
    path("health/", health_check, name="health-check-alias"),
    path("health", health_check, name="health-check-alias-noslash"),
    path("api/metrics/", metrics_view, name="metrics"),
    path("api/writing/analyze/", WritingAnalysisView.as_view(), name="writing-analysis"),
    path("api/writing/compare/", DocumentCompareView.as_view(), name="document-compare"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/auth/", include("accounts.urls")),
    path("api/admin/", include("core.admin_urls")),
    path("api/plagiarism/", include("plagiarism.urls")),
    path("api/documents/", include("documents.urls")),
    path("api/lti/", include("lti.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
