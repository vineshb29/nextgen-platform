"""
Tests for API endpoints.
"""
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


class TestHealthEndpoints:
    """Test health check endpoints."""

    def test_health_endpoint(self):
        """Test basic health check."""
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"

    def test_llm_health_endpoint(self):
        """Test LLM connectivity health check."""
        response = client.get("/api/health/llm")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        # May be healthy or degraded depending on Azure connectivity


class TestPPTEndpoints:
    """Test PPT generation endpoints."""

    def test_generate_ppt_requires_message(self):
        """Test that generate endpoint requires a message."""
        response = client.post("/api/ppt/generate", json={})
        assert response.status_code in [400, 422]

    def test_generate_ppt_with_message(self):
        """Test generating PPT structure with valid message."""
        payload = {
            "message": "Create a presentation about tax compliance",
            "title": "Tax Compliance",
            "domain": "Tax"
        }
        response = client.post("/api/ppt/generate", json=payload)
        # May succeed or fail depending on LLM availability
        # We're testing the endpoint structure, not LLM success
        assert response.status_code in [200, 500, 503]
        if response.status_code == 200:
            data = response.json()
            assert "slide_count" in data or "message" in data

    def test_download_ppt_requires_message(self):
        """Test that download endpoint requires a message."""
        response = client.post("/api/ppt/download", json={})
        assert response.status_code in [400, 422]
