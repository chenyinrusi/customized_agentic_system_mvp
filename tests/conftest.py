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
def mock_env(monkeypatch):
    """Set common environment variables for testing."""
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-deepseek")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-openai")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setenv("AGENT_API_KEY", "")
    monkeypatch.setenv("TOOL_ENABLED", "true")
    monkeypatch.setenv("GOVERNANCE_RATE_LIMIT", "10")
    monkeypatch.setenv("TOOL_MAX_ROUNDS", "3")
