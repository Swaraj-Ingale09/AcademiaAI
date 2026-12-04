import pytest
from rest_framework import status


class TestHealthCheck:
    def test_health_check(self, api_client):
        response = api_client.get("/api/health/")
        assert response.status_code in [200, 503]
        data = response.json()
        assert "status" in data
        assert "checks" in data
        assert "database" in data["checks"]
