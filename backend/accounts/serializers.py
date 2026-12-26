from rest_framework import serializers
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True, min_length=8)
    university = serializers.CharField(required=False, allow_blank=True)
    # ChoiceField: a plain CharField let clients store arbitrary role strings
    # ("admin" etc.) that bypassed User.ROLE_CHOICES.
    role = serializers.ChoiceField(choices=User.ROLE_CHOICES, required=False, default="student")

    class Meta:
        model = User
        fields = [
            "id", "email", "username", "password", "password_confirm",
            "university", "role",
        ]

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords do not match"})
        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        user = User.objects.create_user(**validated_data)
        return user


class UserSerializer(serializers.ModelSerializer):
    storage_used_mb = serializers.ReadOnlyField()
    storage_limit_mb = serializers.ReadOnlyField()
    can_scan = serializers.ReadOnlyField()
    # Read-only no matter what: never mass-assignable via PATCH /auth/profile/,
    # only computed from the server-side is_staff/is_superuser flags.
    is_admin = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "email", "username", "university", "role",
            "is_premium", "storage_used", "storage_used_mb",
            "storage_limit", "storage_limit_mb", "scans_this_month",
            "scans_limit", "can_scan", "email_verified", "is_admin",
        ]
        read_only_fields = [
            # ProfileView is a RetrieveUpdateAPIView on this serializer — every
            # field left writable here was mass-assignable via
            # PATCH /api/auth/profile/. Quota/role/email must never be
            # self-service: scans_limit/storage_limit were a free quota
            # bypass, and email changes require re-verification.
            "id", "email", "role", "is_premium", "storage_used",
            "storage_limit", "scans_this_month", "scans_limit",
            "email_verified", "is_admin",
        ]


class CustomTokenObtainSerializer(TokenObtainPairSerializer):
    """Custom JWT serializer that uses email as the username field."""
    username_field = "email"

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["email"] = user.email
        token["role"] = user.role
        token["username"] = user.username
        return token
