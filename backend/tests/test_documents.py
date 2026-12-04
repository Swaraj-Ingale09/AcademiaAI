import pytest
from rest_framework import status


@pytest.mark.django_db
class TestDocuments:
    def test_document_list_requires_auth(self, api_client):
        response = api_client.get("/api/documents/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_document_list(self, auth_client):
        response = auth_client.get("/api/documents/")
        assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
class TestFormatCheck:
    def test_format_check_requires_auth(self, api_client):
        response = api_client.post("/api/documents/check-format/", {
            "text": "test",
            "standards": ["apa"],
        })
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_format_check_no_standards(self, auth_client):
        response = auth_client.post("/api/documents/check-format/", {
            "text": "test",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_format_check_no_text(self, auth_client):
        response = auth_client.post("/api/documents/check-format/", {
            "standards": ["apa"],
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_format_check_single_standard(self, auth_client):
        response = auth_client.post("/api/documents/check-format/", {
            "text": "This is a test document for format checking.",
            "standards": ["apa"],
        })
        assert response.status_code == status.HTTP_200_OK
        assert "results" in response.data
        assert len(response.data["results"]) == 1
        assert response.data["results"][0]["standard"] == "apa"

    def test_format_check_multiple_standards(self, auth_client):
        response = auth_client.post(
            "/api/documents/check-format/",
            {"text": "This is a test document for format checking.", "standards": ["apa", "ieee"]},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == 2

    def test_format_check_all_standards(self, auth_client):
        standards = ["ieee", "apa", "mla", "chicago", "harvard", "vancouver", "nature", "elsevier", "springer"]
        response = auth_client.post(
            "/api/documents/check-format/",
            {"text": "This is a test document.", "standards": standards},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) == len(standards)


@pytest.mark.django_db
class TestCitations:
    def test_citation_list(self, auth_client):
        response = auth_client.get("/api/documents/citations/")
        assert response.status_code == status.HTTP_200_OK

    def test_citation_create_requires_doi_or_title(self, auth_client):
        response = auth_client.post("/api/documents/citations/create/", {
            "citation_style": "apa",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_citation_create_with_title(self, auth_client):
        response = auth_client.post("/api/documents/citations/create/", {
            "title": "Test Paper",
            "authors": ["Author One"],
            "year": "2024",
            "citation_style": "apa",
        })
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["title"] == "Test Paper"

    def test_citation_create_with_doi(self, auth_client):
        response = auth_client.post("/api/documents/citations/create/", {
            "doi": "10.1038/s41586-020-2649-2",
            "citation_style": "apa",
        })
        assert response.status_code in [201, 500]  # May fail if CrossRef is down

    def test_citation_styles(self, auth_client):
        for style in ["apa", "mla", "chicago", "harvard", "ieee", "vancouver"]:
            response = auth_client.post("/api/documents/citations/create/", {
                "title": f"Test Paper {style}",
                "citation_style": style,
            })
            assert response.status_code == status.HTTP_201_CREATED


@pytest.mark.django_db
class TestResearchSearch:
    def test_search_requires_auth(self, api_client):
        response = api_client.get("/api/documents/citations/search/", {"q": "test"})
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_search_no_query(self, auth_client):
        response = auth_client.get("/api/documents/citations/search/")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_search_crossref(self, auth_client):
        response = auth_client.get("/api/documents/citations/search/", {
            "q": "machine learning",
            "source": "crossref",
        })
        assert response.status_code == status.HTTP_200_OK
        assert "results" in response.data
        assert "count" in response.data
