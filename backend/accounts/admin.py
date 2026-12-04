from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html
from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    model = User
    list_display = [
        "email", "username", "role", "university",
        "is_premium", "scans_this_month", "scans_limit",
        "storage_used_mb_display", "is_staff", "is_active",
    ]
    list_filter = ["role", "is_premium", "is_staff", "is_active"]
    search_fields = ["email", "username", "university"]
    ordering = ["-date_joined"]

    fieldsets = (
        (None, {"fields": ("email", "username", "password")}),
        ("Personal Info", {"fields": ("university", "role")}),
        ("Subscription", {"fields": ("is_premium", "premium_expires_at")}),
        ("Limits", {"fields": ("storage_used", "storage_limit", "scans_this_month", "scans_limit", "monthly_reset_at")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "username", "password1", "password2", "university", "role", "is_active", "is_staff"),
        }),
    )

    def storage_used_mb_display(self, obj):
        return f"{obj.storage_used_mb} MB / {obj.storage_limit_mb} MB"
    storage_used_mb_display.short_description = "Storage"
