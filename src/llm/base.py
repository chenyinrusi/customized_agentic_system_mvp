"""LLM base — provider-agnostic interface."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, AsyncIterator, Optional

from src.core.message import Message, Role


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

    def __init__(self, model: str, api_key: Optional[str] = None, stats_tracker: Any = None):
        self.model = model
        self.api_key = api_key
        self._stats_tracker = stats_tracker

    @abstractmethod
    async def chat(self, messages: list[Message], tools: Optional[list[ToolDefinition]] = None,
                   temperature: float = 0.7, max_tokens: int = 4096) -> LLMResponse: ...

    @abstractmethod
    async def stream_chat(self, messages: list[Message], tools: Optional[list[ToolDefinition]] = None,
                          temperature: float = 0.7, max_tokens: int = 4096) -> AsyncIterator[str]: ...

    @abstractmethod
    def supports_tools(self) -> bool: ...

    def token_count(self, text: str) -> int:
        return len(text) // 4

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
