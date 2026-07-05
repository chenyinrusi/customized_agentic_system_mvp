"""Tests for tools/base.py — ToolResult, BaseTool, ToolRegistry."""
import pytest
from src.tools.base import ToolResult, BaseTool, ToolRegistry


class TestToolResult:
    def test_success(self):
        r = ToolResult(success=True, data={"lines": 10})
        assert r.success is True
        assert r.data == {"lines": 10}
        assert r.error == ""

    def test_failure(self):
        r = ToolResult(success=False, error="File not found")
        assert r.success is False
        assert r.error == "File not found"

    def test_truncated(self):
        r = ToolResult(success=True, data={"content": "x" * 1000}, truncated=True)
        assert r.truncated is True

    def test_to_dict_success(self):
        r = ToolResult(success=True, data={"count": 5})
        d = r.to_dict()
        assert d["success"] is True
        assert d["data"] == {"count": 5}

    def test_to_dict_failure(self):
        r = ToolResult(success=False, error="oops")
        d = r.to_dict()
        assert d["success"] is False
        assert d["error"] == "oops"


class FakeTool(BaseTool):
    name = "fake_tool"
    description = "A test tool"
    risk_level = "safe"
    parameters = {
        "type": "object",
        "properties": {"arg": {"type": "string"}},
        "required": ["arg"],
    }

    async def execute(self, arg: str = "default", _allow_outside: bool = False) -> ToolResult:
        return ToolResult(success=True, data={"arg": arg})


class FailingTool(BaseTool):
    name = "failing_tool"
    description = "Always fails"
    risk_level = "safe"
    parameters = {"type": "object", "properties": {}}

    async def execute(self, _allow_outside: bool = False) -> ToolResult:
        raise RuntimeError("Simulated failure")


class TestToolRegistry:
    @pytest.fixture
    def registry(self):
        r = ToolRegistry()
        r.register(FakeTool())
        return r

    def test_register_and_get(self, registry):
        tool = registry.get("fake_tool")
        assert tool is not None
        assert tool.name == "fake_tool"
        assert tool.risk_level == "safe"

    def test_get_nonexistent(self, registry):
        assert registry.get("nonexistent") is None

    def test_unregister(self, registry):
        registry.unregister("fake_tool")
        assert registry.get("fake_tool") is None

    def test_list_tools(self, registry):
        tools = registry.list_tools()
        assert "fake_tool" in tools

    def test_get_definitions(self, registry):
        defs = registry.get_definitions()
        assert len(defs) == 1
        assert defs[0]["type"] == "function"
        assert defs[0]["function"]["name"] == "fake_tool"

    @pytest.mark.asyncio
    async def test_execute_success(self, registry):
        result = await registry.execute("fake_tool", {"arg": "hello"})
        assert result.success is True
        assert result.data["arg"] == "hello"

    @pytest.mark.asyncio
    async def test_execute_unknown_tool(self, registry):
        result = await registry.execute("nonexistent", {})
        assert result.success is False
        assert "Unknown tool" in result.error

    @pytest.mark.asyncio
    async def test_execute_tool_raises(self):
        registry = ToolRegistry()
        registry.register(FailingTool())
        result = await registry.execute("failing_tool", {})
        assert result.success is False
        assert "RuntimeError" in result.error