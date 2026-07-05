"""Integration tests for backend API endpoints."""
import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(mock_env):
    """Create a TestClient for the FastAPI app."""
    from backend.main import app
    with TestClient(app) as c:
        yield c


class TestHealthEndpoint:
    def test_health_returns_ok(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "version" in data


class TestAuthMiddleware:
    def test_chat_endpoint_no_auth_when_empty(self, client):
        """When AGENT_API_KEY is empty, endpoints should work without auth."""
        # The mock_env fixture sets AGENT_API_KEY=""
        response = client.get("/chat/providers")
        assert response.status_code == 200
        providers = response.json()
        assert "deepseek" in providers

    def test_chat_endpoint_requires_auth_when_set(self, mock_env, monkeypatch):
        """When AGENT_API_KEY is set, endpoints should return 401."""
        monkeypatch.setenv("AGENT_API_KEY", "secret-key-123")
        # Need to re-import/reload settings — just check with direct call
        from backend.main import app
        # Set the config value directly for this test
        from backend.config import settings
        original = settings.agent_api_key
        settings.agent_api_key = "secret-key-123"
        try:
            with TestClient(app) as c:
                response = c.get("/chat/providers")
                assert response.status_code == 401
                assert "detail" in response.json()
        finally:
            settings.agent_api_key = original

    def test_chat_with_valid_api_key(self, mock_env, monkeypatch):
        """Valid X-API-Key should be accepted."""
        monkeypatch.setenv("AGENT_API_KEY", "secret-key-123")
        from backend.main import app
        from backend.config import settings
        original = settings.agent_api_key
        settings.agent_api_key = "secret-key-123"
        try:
            with TestClient(app) as c:
                response = c.get("/chat/providers", headers={"X-API-Key": "secret-key-123"})
                assert response.status_code == 200
        finally:
            settings.agent_api_key = original

    def test_health_always_allowed(self, client):
        """Health endpoint should never require auth."""
        response = client.get("/health")
        assert response.status_code == 200


class TestChatProviders:
    def test_returns_all_providers(self, client):
        response = client.get("/chat/providers")
        assert response.status_code == 200
        data = response.json()
        assert "deepseek" in data
        assert "openai" in data
        assert "gemini" in data

    def test_provider_has_models(self, client):
        response = client.get("/chat/providers")
        data = response.json()
        for provider_key in data:
            assert "models" in data[provider_key]
            assert len(data[provider_key]["models"]) > 0


class TestChatStream:
    def test_stream_no_api_key_fails(self, client, monkeypatch):
        """When no API key is configured, stream endpoint returns 400."""
        # Ensure no real API key
        monkeypatch.setenv("DEEPSEEK_API_KEY", "")
        monkeypatch.setenv("OPENAI_API_KEY", "")
        monkeypatch.setenv("GEMINI_API_KEY", "")
        response = client.post("/chat/stream", json={
            "message": "Hello",
            "provider": "deepseek",
            "model": "deepseek-v4-flash",
        })
        # Should fail with 400 (no API key) rather than hitting the LLM
        assert response.status_code == 400


class TestStatsEndpoints:
    def test_summary_returns_success(self, client):
        response = client.get("/stats/summary")
        assert response.status_code == 200
        data = response.json()
        assert "total_calls" in data
        assert "by_agent" in data

    def test_filters_returns_success(self, client):
        response = client.get("/stats/filters")
        assert response.status_code == 200
        data = response.json()
        assert "agents" in data
        assert "models" in data

    def test_sessions_returns_success(self, client):
        response = client.get("/stats/sessions")
        assert response.status_code == 200
        data = response.json()
        assert "sessions" in data
        assert "total" in data

    def test_trends_returns_success(self, client):
        response = client.get("/stats/trends?bucket=hour")
        assert response.status_code == 200
        data = response.json()
        assert "bucket" in data
        assert "points" in data

    def test_budget_returns_success(self, client):
        response = client.get("/stats/budget")
        assert response.status_code == 200
        data = response.json()
        assert "budget_limit" in data
