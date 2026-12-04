from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

User = get_user_model()


class AuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.register_url = "/api/auth/register/"
        self.login_url = "/api/auth/login/"

    def test_register(self):
        data = {
            "email": "new@example.com",
            "username": "newuser",
            "password": "securepass123",
            "password_confirm": "securepass123",
            "university": "MIT",
            "role": "student",
        }
        response = self.client.post(self.register_url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("tokens", response.data)
        self.assertIn("user", response.data)

    def test_register_password_mismatch(self):
        data = {
            "email": "new@example.com",
            "username": "newuser",
            "password": "securepass123",
            "password_confirm": "differentpass",
            "university": "MIT",
            "role": "student",
        }
        response = self.client.post(self.register_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login(self):
        User.objects.create_user(
            email="test@example.com", password="testpass123", username="testuser"
        )
        data = {"email": "test@example.com", "password": "testpass123"}
        response = self.client.post(self.login_url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_login_invalid_credentials(self):
        data = {"email": "wrong@example.com", "password": "wrongpass"}
        response = self.client.post(self.login_url, data)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_profile_authenticated(self):
        user = User.objects.create_user(
            email="test@example.com", password="testpass123", username="testuser"
        )
        self.client.force_authenticate(user=user)
        response = self.client.get("/api/auth/profile/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], "test@example.com")

    def test_profile_unauthenticated(self):
        response = self.client.get("/api/auth/profile/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class PlagiarismTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="test@example.com", password="testpass123", username="testuser"
        )
        self.client.force_authenticate(user=self.user)

    def test_plagiarism_check_empty(self):
        response = self.client.post("/api/plagiarism/check/", {"text": ""})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_plagiarism_check_no_text(self):
        response = self.client.post("/api/plagiarism/check/", {})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_plagiarism_history(self):
        response = self.client.get("/api/plagiarism/history/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_paraphrase_empty(self):
        response = self.client.post("/api/plagiarism/paraphrase/", {"text": ""})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_paraphrase_short_text(self):
        response = self.client.post("/api/plagiarism/paraphrase/", {"text": "Hello world"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_grammar_check_empty(self):
        response = self.client.post("/api/plagiarism/grammar-check/", {"text": ""})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class DocumentTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="test@example.com", password="testpass123", username="testuser"
        )
        self.client.force_authenticate(user=self.user)

    def test_document_list(self):
        response = self.client.get("/api/documents/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_document_create(self):
        data = {
            "title": "Test Document",
            "doc_type": "paper",
            "format_standard": "ieee",
            "content": {"title": "Test", "text": "Test content"},
        }
        response = self.client.post("/api/documents/", data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_format_check_no_document(self):
        response = self.client.post(
            "/api/documents/check-format/",
            {"document_id": 9999, "standard": "ieee"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
