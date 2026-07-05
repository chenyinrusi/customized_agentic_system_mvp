"""Tool base — defines the tool interface and registry for MVP Phase 2."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ToolResult:
    """Result of a tool execution."""
    success: bool
    data: Any = None
    error: str = ""
    truncated: bool = False

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "data": self.data,
            "error": self.error,
            "truncated": self.truncated,
        }


class BaseTool(ABC):
    """Abstract base for all tools."""

    name: str = ""
    description: str = ""
    parameters: dict = field(default_factory=dict)
    risk_level: str = "safe"       # "safe" | "moderate" | "dangerous"
    role_required: str = "user"    # "user" | "developer" | "admin"
    idempotent: bool = True

    @abstractmethod
    async def execute(self, **params) -> ToolResult:
        """Execute the tool with given parameters."""
        ...

    def to_definition(self) -> dict:
        """Return tool definition in OpenAI-compatible format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


class ToolRegistry:
    """Central registry for tool registration and dispatch."""

    def __init__(self):
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.name] = tool

    def unregister(self, name: str) -> None:
        self._tools.pop(name, None)

    def get(self, name: str) -> Optional[BaseTool]:
        return self._tools.get(name)

    def list_tools(self) -> list[str]:
        return list(self._tools.keys())

    def get_definitions(self) -> list[dict]:
        """Return all tool definitions in LLM-compatible format."""
        return [t.to_definition() for t in self._tools.values()]

    async def execute(self, name: str, args: dict[str, Any], allow_outside: bool = False) -> ToolResult:
        """Execute a tool by name with arguments.

        Args:
            allow_outside: If True, inject _allow_outside flag to skip workspace boundary checks.
                           Never sourced from LLM-provided args — only from the caller.
        """
        tool = self._tools.get(name)
        if tool is None:
            return ToolResult(success=False, error=f"Unknown tool: {name}")
        try:
            safe_args = {k: v for k, v in args.items() if k != "_allow_outside"}
            return await tool.execute(**safe_args, _allow_outside=allow_outside)
        except Exception as e:
            return ToolResult(success=False, error=f"{type(e).__name__}: {e}")