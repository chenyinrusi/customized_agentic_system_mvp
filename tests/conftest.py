"""Shared pytest fixtures."""
import sys
from pathlib import Path

# Ensure project root in sys.path
_project_root = Path(__file__).resolve().parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

import pytest
import tempfile
import os


@pytest.fixture
def temp_workspace():
    """Create a temporary workspace directory with test files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        ws = Path(tmpdir)
        # Create a test file
        (ws / "hello.txt").write_text("Hello World\nLine 2\nLine 3\nLine 4\nLine 5\n", encoding="utf-8")
        # Create a subdirectory
        (ws / "sub").mkdir()
        (ws / "sub" / "nested.txt").write_text("Nested content\n", encoding="utf-8")
        # Create a .hidden file
        (ws / ".gitignore").write_text("*.pyc\n", encoding="utf-8")
        yield ws


@pytest.fixture
def mock_stats_jsonl(monkeypatch, tmp_path):
    """Create a temporary stats JSONL file with test data."""
    import json
    p = tmp_path / "test_stats.jsonl"
    records = [
        {"agent_name": "agent-x", "model": "model-a", "timestamp": "2026-01-01T10:00:00Z", "record_id": "r1", "session_id": "s1", "tokens_in": 100, "tokens_out": 50, "cost_usd": 0.0001, "duration_ms": 100, "provider": "p1", "quality": ""},
        {"agent_name": "agent-x", "model": "model-b", "timestamp": "2026-01-02T11:00:00Z", "record_id": "r2", "session_id": "s1", "tokens_in": 200, "tokens_out": 100, "cost_usd": 0.0002, "duration_ms": 200, "provider": "p1", "quality": ""},
        {"agent_name": "agent-y", "model": "model-c", "timestamp": "2026-01-03T12:00:00Z", "record_id": "r3", "session_id": "s2", "tokens_in": 300, "tokens_out": 150, "cost_usd": 0.0003, "duration_ms": 300, "provider": "p2", "quality": ""},
        {"agent_name": "agent-y", "model": "model-d", "timestamp": "2026-01-04T13:00:00Z", "record_id": "r4", "session_id": "s2", "tokens_in": 400, "tokens_out": 200, "cost_usd": 0.0004, "duration_ms": 400, "provider": "p2", "quality": ""},
        {"agent_name": "agent-z", "model": "model-e", "timestamp": "2026-01-05T14:00:00Z", "record_id": "r5", "session_id": "s3", "tokens_in": 500, "tokens_out": 250, "cost_usd": 0.0005, "duration_ms": 500, "provider": "p3", "quality": ""},
    ]
    with open(p, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")
    import backend.api.stats as stats_mod
    original = stats_mod._stats_path
    monkeypatch.setattr(stats_mod, "_stats_path", lambda: p)
    yield p
    # Restore original (monkeypatch cleans up automatically, but explicit for clarity)
    monkeypatch.setattr(stats_mod, "_stats_path", original)


@pytest.fixture
def mock_env(monkeypatch):
    """Set common environment variables for testing."""
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-deepseek")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-openai")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setenv("AGENT_API_KEY", "")
    monkeypatch.setenv("TOOL_ENABLED", "true")
    monkeypatch.setenv("GOVERNANCE_RATE_LIMIT", "10")
    monkeypatch.setenv("TOOL_MAX_ROUNDS", "3")
