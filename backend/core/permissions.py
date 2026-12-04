from rest_framework.permissions import BasePermission


class IsOwner(BasePermission):
    """Object-level permission: only allow owner of an object."""

    def has_object_permission(self, request, view, obj):
        return obj.user == request.user


class IsPremiumUser(BasePermission):
    """Requires the user to have a premium subscription."""

    def has_permission(self, request, view):
        return request.user and request.user.is_premium


class IsOwnerOrReadOnly(BasePermission):
    """Object-level: allow read for anyone, write only for owner."""

    def has_object_permission(self, request, view, obj):
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        return obj.user == request.user


class IsEmailVerified(BasePermission):
    """Requires the user to have a verified email address."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if not request.user.email_verified:
            self.message = "Please verify your email to access this feature."
            return False
        return True
