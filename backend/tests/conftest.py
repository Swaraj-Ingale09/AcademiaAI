import pytest
from unittest.mock import patch, MagicMock
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.core.cache import cache
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from io import BytesIO

User = get_user_model()

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def disable_throttling(settings):
    settings.REST_FRAMEWORK = {
        **settings.REST_FRAMEWORK,
        "DEFAULT_THROTTLE_CLASSES": [],
        "DEFAULT_THROTTLE_RATES": {},
    }


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def ai_service_defaults(monkeypatch):
    """Offline-by-default AI settings for the whole suite.

    * GROQ_DAILY_REQUEST_LIMIT=0 — the org-level Groq guard reads a real
      Redis counter; tests must never depend on (or exhaust) a developer's
      local quota. Quota tests re-enable it per-test.
    * GRAMMAR_ENGINE=llm — the shipped default is ``hybrid`` (LanguageTool
      first), which would fire real HTTP during grammar tests. Existing
      tests mock the LLM path; LanguageTool tests opt into their own
      engine per-test.
    """
    monkeypatch.setenv("GROQ_DAILY_REQUEST_LIMIT", "0")
    monkeypatch.setenv("GRAMMAR_ENGINE", "llm")


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="test@test.com",
        username="testuser",
        password="testpass123",
        university="MIT",
        role="student",
        email_verified=True,
    )


@pytest.fixture
def auth_client(api_client, user):
    api_client.force_authenticate(user=user)
    return api_client


@pytest.fixture
def premium_user(db):
    return User.objects.create_user(
        email="premium@test.com",
        username="premiumuser",
        password="testpass123",
        is_premium=True,
        email_verified=True,
    )


@pytest.fixture
def premium_client(api_client, premium_user):
    api_client.force_authenticate(user=premium_user)
    return api_client


@pytest.fixture
def limit_reached_user(db):
    return User.objects.create_user(
        email="limited@test.com",
        username="limiteduser",
        password="testpass123",
        scans_this_month=50,
        scans_limit=50,
        email_verified=True,
    )


@pytest.fixture
def limit_reached_client(api_client, limit_reached_user):
    api_client.force_authenticate(user=limit_reached_user)
    return api_client


@pytest.fixture
def second_user(db):
    return User.objects.create_user(
        email="second@test.com",
        username="seconduser",
        password="testpass123",
        university="Stanford",
        role="researcher",
        email_verified=True,
    )


@pytest.fixture
def user_tokens(user):
    refresh = RefreshToken.for_user(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
    }


@pytest.fixture
def sample_text():
    return (
        "The comprehensive analysis demonstrates significant findings in the realm of "
        "artificial intelligence. Furthermore, the methodology employed in this study "
        "leverages cutting-edge techniques to shed light on the multifaceted landscape "
        "of modern research. It is important to note that numerous studies have emerged "
        "as pivotal in this regard. In conclusion, the results indicate a paradigm shift "
        "in our understanding of the subject matter."
    )


@pytest.fixture
def human_text():
    return (
        "So yesterday I was walking my dog and I saw this weird thing on the ground. "
        "I picked it up and it was like a old coin or something. My dog kept barking "
        "at it which was pretty funny. I showed it to my neighbor and he said it might "
        "be from the 1920s which is crazy. I think I'll take it to a museum next week "
        "to see what they say about it. Pretty cool find for a random Tuesday morning."
    )
