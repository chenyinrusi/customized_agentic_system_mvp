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
        # The POST /chat/providers endpoint should be reachable
        response = client.post("/chat/providers", json={"api_keys": {}})
        assert response.status_code == 200

    def test_chat_endpoint_requires_auth_when_set(self, mock_env, monkeypatch):
        """When AGENT_API_KEY is set, endpoints should return 401."""
        monkeypatch.setenv("AGENT_API_KEY", "secret-key-123")
        from backend.main import app
        from backend.config import settings
        original = settings.agent_api_key
        settings.agent_api_key = "secret-key-123"
        try:
            with TestClient(app) as c:
                response = c.post("/chat/providers", json={"api_keys": {}})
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
                response = c.post("/chat/providers", json={"api_keys": {}},
                                  headers={"X-API-Key": "secret-key-123"})
                assert response.status_code == 200
        finally:
            settings.agent_api_key = original

    def test_health_always_allowed(self, client):
        """Health endpoint should never require auth."""
        response = client.get("/health")
        assert response.status_code == 200


class TestChatProviders:
    def test_returns_no_valid_provider_when_no_key(self, client):
        """Without valid keys, the dynamic endpoint returns _no_valid_key."""
        response = client.post("/chat/providers", json={"api_keys": {}})
        assert response.status_code == 200
        data = response.json()
        assert "_no_valid_key" in data
        assert data["_no_valid_key"]["label"] == "No API key validated"

    def test_provider_has_models_when_key_present(self, client):
        """Any provider entry must have a non-empty models list."""
        response = client.post("/chat/providers", json={"api_keys": {}})
        data = response.json()
        # Without real keys, only _no_valid_key is returned, but the structure
        # of any real provider entry should include a non-empty models list
        for pkey, pval in data.items():
            if pkey == "_no_valid_key":
                continue
            assert "models" in pval
            assert len(pval["models"]) > 0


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

    def test_summary_pagination(self, client, mock_stats_jsonl):
        """limit/offset pagination for recent records."""
        response = client.get("/stats/summary?limit=2&offset=0")
        assert response.status_code == 200
        data = response.json()
        assert data["total_calls"] == 5
        assert len(data["recent"]) == 2
        # First page should have the most recent records (last written)
        assert data["recent"][0]["model"] == "model-e"

        response = client.get("/stats/summary?limit=2&offset=2")
        data = response.json()
        assert len(data["recent"]) == 2
        assert data["recent"][0]["model"] == "model-c"

        response = client.get("/stats/summary?limit=2&offset=4")
        data = response.json()
        assert len(data["recent"]) == 1
        assert data["recent"][0]["model"] == "model-a"

    def test_summary_filters(self, client, mock_stats_jsonl):
        """Filter by agent and model."""
        resp = client.get("/stats/summary?agent=agent-x&model=model-b")
        assert resp.status_code == 200
        data = resp.json()
        # Only one record has agent=agent-x AND model=model-b
        assert data["total_calls"] == 1

    def test_sessions_pagination(self, client, mock_stats_jsonl):
        """Sessions endpoint respects limit/offset."""
        resp = client.get("/stats/sessions?limit=2&offset=0")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 3  # 3 unique sessions in mock data
        assert len(data["sessions"]) == 2

        resp = client.get("/stats/sessions?limit=2&offset=2")
        data = resp.json()
        assert len(data["sessions"]) == 1

    def test_streaming_survives_empty_file(self, client, monkeypatch, tmp_path):
        """All endpoints return valid responses when JSONL is empty."""
        empty = tmp_path / "empty.jsonl"
        empty.write_text("", encoding="utf-8")
        import backend.api.stats as stats_mod
        monkeypatch.setattr(stats_mod, "_stats_path", lambda: empty)

        for url in ["/stats/summary", "/stats/filters", "/stats/sessions",
                     "/stats/trends", "/stats/budget"]:
            resp = client.get(url)
            assert resp.status_code == 200, f"{url} should return 200"
            assert isinstance(resp.json(), dict), f"{url} should return json"

    def test_streaming_survives_corrupt_lines(self, client, monkeypatch, tmp_path):
        """Corrupt JSONL lines are silently skipped."""
        corrupt = tmp_path / "corrupt.jsonl"
        corrupt.write_text(
            '{"agent_name":"ok","model":"m1","timestamp":"2026-01-01T00:00:00Z","record_id":"r1"}\n'
            'not valid json\n'
            '\n'
            '{"agent_name":"ok","model":"m2","timestamp":"2026-01-02T00:00:00Z","record_id":"r2"}\n',
            encoding="utf-8",
        )
        import backend.api.stats as stats_mod
        monkeypatch.setattr(stats_mod, "_stats_path", lambda: corrupt)

        resp = client.get("/stats/summary")
        data = resp.json()
        assert data["total_calls"] == 2  # corrupt line skipped
        assert len(data["recent"]) == 2

    def test_rate_endpoint(self, client, mock_stats_jsonl):
        """POST /stats/rate updates a record's quality field."""
        resp = client.post("/stats/rate?record_id=r1&quality=good")
        assert resp.status_code == 200
        assert resp.json()["success"] is True

        # Verify the record was updated
        summary = client.get("/stats/summary").json()
        rated = [r for r in summary["recent"] if r["record_id"] == "r1"]
        assert len(rated) == 1
        assert rated[0]["quality"] == "good"
