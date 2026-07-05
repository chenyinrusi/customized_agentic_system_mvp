"""StatsTracker — records every LLM call to JSONL."""
from __future__ import annotations

import json
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .models import LLMCallRecord, estimate_cost
from ..utils.logging import get_logger
from ..utils.metrics import LLM_CALLS_TOTAL

logger = get_logger(__name__)

_tracking_ctx: ContextVar[dict] = ContextVar("tracking_ctx", default={})
_global_tracker_obj: Optional["StatsTracker"] = None


def set_tracking_context(session_id="", agent_name="", task_id="", step=0):
    _tracking_ctx.set({"session_id": session_id, "agent_name": agent_name, "task_id": task_id, "step": str(step)})


def get_tracking_context() -> dict:
    return _tracking_ctx.get()


def set_global_tracker(tracker: "StatsTracker"):
    global _global_tracker_obj
    _global_tracker_obj = tracker


def get_global_tracker() -> Optional["StatsTracker"]:
    global _global_tracker_obj
    return _global_tracker_obj


class StatsTracker:
    def __init__(self, log_dir="logs", log_file="stats.jsonl"):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = self.log_dir / log_file

    def record(self, session_id="", agent_name="", model="", tokens_in=0, tokens_out=0,
               duration_ms=0, provider="", task_id="", step=0):
        record = LLMCallRecord(
            session_id=session_id,
            agent_name=agent_name,
            model=model,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=estimate_cost(model, tokens_in, tokens_out),
            duration_ms=duration_ms,
            provider=provider,
            task_id=task_id,
            step=step,
        )
        LLM_CALLS_TOTAL.labels(provider=provider or "unknown", model=model or "unknown").inc()
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record.to_dict()) + "\n")
        return record
