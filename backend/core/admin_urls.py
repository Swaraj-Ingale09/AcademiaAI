from django.urls import path

from .admin_views import (
    AdminActionsView,
    AdminActivityView,
    AdminFeatureUsageView,
    AdminOverviewView,
    AdminUsersView,
)

urlpatterns = [
    path("overview/", AdminOverviewView.as_view(), name="admin-overview"),
    path("users/", AdminUsersView.as_view(), name="admin-users"),
    path("feature-usage/", AdminFeatureUsageView.as_view(), name="admin-feature-usage"),
    path("activity/", AdminActivityView.as_view(), name="admin-activity"),
    path("actions/", AdminActionsView.as_view(), name="admin-actions"),
]
