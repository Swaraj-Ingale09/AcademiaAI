from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (
    RegisterView,
    CustomTokenObtainPairView,
    CookieTokenRefreshView,
    LogoutView,
    ProfileView,
    ChangePasswordView,
    UserStatsView,
    ActivityView,
    SendVerificationView,
    VerifyEmailView,
    SendPasswordResetView,
    VerifyPasswordResetCodeView,
    CompletePasswordResetView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", CustomTokenObtainPairView.as_view(), name="token_obtain_pair"),
    # Cookie-aware refresh (reads from httpOnly cookie, falls back to body)
    path("token/refresh/", CookieTokenRefreshView.as_view(), name="token_refresh"),
    # Legacy header-only refresh kept for backwards compat (direct simplejwt view)
    path("token/refresh/header/", TokenRefreshView.as_view(), name="token_refresh_header"),
    # Logout — blacklists token and clears cookies
    path("logout/", LogoutView.as_view(), name="logout"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
    path("stats/", UserStatsView.as_view(), name="user-stats"),
    path("activity/", ActivityView.as_view(), name="user-activity"),
    path("send-verification/", SendVerificationView.as_view(), name="send-verification"),
    path("verify-email/", VerifyEmailView.as_view(), name="verify-email"),
    path("send-reset/", SendPasswordResetView.as_view(), name="send-reset"),
    path("verify-reset-code/", VerifyPasswordResetCodeView.as_view(), name="verify-reset-code"),
    path("complete-reset/", CompletePasswordResetView.as_view(), name="complete-reset"),
]
