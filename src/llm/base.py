"""LLM base — provider-agnostic interface with shared helpers."""
import json as _json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, AsyncIterator, Optional, Sequence

from src.core.message import Message


class LLMProvider(str, Enum):
    OPENAI = "openai"
    GEMINI = "gemini"
    DEEPSEEK = "deepseek"
    OLLAMA = "ollama"


@dataclass
class LLMResponse:
    content: str
    reasoning_content: Optional[str] = None
    tool_calls: Optional[list[dict[str, Any]]] = None
    finish_reason: str = "stop"
    usage: dict[str, int] = field(default_factory=dict)


@dataclass
class ToolDefinition:
    name: str
    description: str
    parameters: dict[str, Any]
    idempotent: bool = True


class BaseLLM(ABC):
    provider: LLMProvider

    def __init__(self, model: str, api_key: Optional[str] = None, stats_tracker: Any = None, thinking: Any = None):
        self.model = model
        self.api_key = api_key
        self._stats_tracker = stats_tracker
        self._thinking = thinking

    # ── Abstract interface ──

    @abstractmethod
    async def chat(self, messages: list[Message], tools: Optional[Sequence[ToolDefinition | dict]] = None,
                   temperature: float = 0.7, max_tokens: int = 4096) -> LLMResponse: ...

    @abstractmethod
    def stream_chat(self, messages: list[Message], tools: Optional[Sequence[ToolDefinition | dict]] = None,
                    temperature: float = 0.7, max_tokens: int = 4096) -> AsyncIterator[str]: ...

    @abstractmethod
    def supports_tools(self) -> bool: ...

    # ── Shared helpers (used by all adapters) ──

    @staticmethod
    def _format_messages(messages: list[Message]) -> list[dict]:
        """Convert Message list to dict list for API consumption."""
        return [m.to_dict() for m in messages]

    @staticmethod
    def _format_tools(tools: list[ToolDefinition | dict]) -> list[dict]:
        """Convert ToolDefinition list to API-compatible format.

        Accepts both ToolDefinition objects and raw dicts (backwards compat).
        """
        formatted: list[dict] = []
        for t in tools:
            if isinstance(t, dict):
                formatted.append(t)
            else:
                formatted.append({
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.parameters,
                    },
                })
        return formatted

    @staticmethod
    def _parse_tool_calls(choice: Any) -> Optional[list[dict[str, Any]]]:
        """Parse tool_calls from an OpenAI-style API response choice.

        Handles common argument parsing edge cases:
        - JSON string → dict
        - malformed JSON → {"_raw": raw_string}
        - already a dict → pass through
        """
        if not getattr(choice, "message", None):
            return None
        raw_calls = getattr(choice.message, "tool_calls", None)
        if not raw_calls:
            return None

        parsed: list[dict[str, Any]] = []
        for tc in raw_calls:
            try:
                args = _json.loads(tc.function.arguments) if isinstance(tc.function.arguments, str) else tc.function.arguments  # noqa: E501
            except (_json.JSONDecodeError, TypeError):
                args = {"_raw": tc.function.arguments}
            parsed.append({
                "id": getattr(tc, "id", ""),
                "type": "function",
                "function": {"name": tc.function.name, "arguments": args},
            })
        return parsed if parsed else None

    # ── Token counting (rough estimate) ──

    def token_count(self, text: str) -> int:
        return len(text) // 4

    # ── Usage recording ──

    def _record_usage(self, response: LLMResponse, duration_ms: float):
        if self._stats_tracker is None:
            return
        try:
            from src.stats.tracker import get_tracking_context
            ctx = get_tracking_context()
            self._stats_tracker.record(
                session_id=ctx.get("session_id", "chat"),
                agent_name=ctx.get("agent_name", "chat"),
                model=self.model,
                tokens_in=response.usage.get("prompt", 0),
                tokens_out=response.usage.get("completion", 0),
                duration_ms=int(duration_ms),
                provider=self.provider.value,
            )
        except Exception:
            pass
