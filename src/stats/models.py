"""Stats data models for LLM call tracking."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone


@dataclass
class LLMCallRecord:
    record_id: str = ""
    session_id: str = ""
    agent_name: str = ""
    model: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    cost_input_usd: float = 0.0
    cost_output_usd: float = 0.0
    duration_ms: int = 0
    timestamp: str = ""
    task_id: str = ""
    step: int = 0
    provider: str = ""
    quality: str = ""
    summary: str = ""

    def __post_init__(self):
        if not self.record_id:
            self.record_id = f"llm-{uuid.uuid4().hex[:8]}"
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat()

    @property
    def total_tokens(self) -> int:
        return self.tokens_in + self.tokens_out

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class SessionStats:
    session_id: str
    calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    total_tokens: int = 0
    cost_usd: float = 0.0
    duration_ms: int = 0


@dataclass
class GrandTotal:
    calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    total_tokens: int = 0
    cost_usd: float = 0.0
    duration_ms: int = 0


def estimate_cost(model: str, tokens_in: int, tokens_out: int) -> float:
    rates = {
        "deepseek-v4-flash": (0.14, 0.28),
        "deepseek-chat": (0.27, 1.10),
        "gpt-4o": (2.50, 10.00),
        "gpt-4o-mini": (0.15, 0.60),
        "gemini-2.5-pro": (1.25, 10.00),
        "gemini-2.5-flash": (0.15, 0.60),
    }
    input_rate, output_rate = rates.get(model, (0, 0))
    return (tokens_in / 1e6) * input_rate + (tokens_out / 1e6) * output_rate
