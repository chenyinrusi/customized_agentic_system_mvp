"""Audit logger — records tool call decisions to JSONL."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


@dataclass
class ToolAuditEvent:
    """A single tool call audit event."""
    tool_name: str
    params: dict[str, Any]
    decision: str          # "allowed" | "denied" | "approved"
    reason: str
    duration_ms: float
    caller_role: str
    timestamp: str = ""

    def to_dict(self) -> dict:
        return {
            "tool": self.tool_name,
            "params": self.params,
            "decision": self.decision,
            "reason": self.reason,
            "duration_ms": round(self.duration_ms, 2),
            "caller_role": self.caller_role,
            "timestamp": self.timestamp or datetime.now(timezone.utc).isoformat(),
        }


def _default_audit_path() -> Path:
    return Path("logs/audit.jsonl")


class AuditLogger:
    """Records tool call decisions to both in-memory buffer and JSONL file.

    In-memory buffer stores the latest ``max_records`` events.
    File is appended to in real-time for persistence.
    """

    def __init__(self, log_path: Optional[str] = None, max_records: int = 500):
        self._max_records = max_records
        self._buffer: list[ToolAuditEvent] = []
        self._log_path = Path(log_path) if log_path else _default_audit_path()
        self._ensure_log_dir()

    def _ensure_log_dir(self):
        self._log_path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, event: ToolAuditEvent) -> None:
        """Record an audit event: in-memory buffer + JSONL file."""
        if not event.timestamp:
            event.timestamp = datetime.now(timezone.utc).isoformat()

        # In-memory buffer (bounded)
        self._buffer.append(event)
        if len(self._buffer) > self._max_records:
            self._buffer.pop(0)

        # File append
        try:
            line = json.dumps(event.to_dict(), ensure_ascii=False)
            with open(self._log_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception as e:
            # Silently handle file write failures
            pass

    def recent(self, limit: int = 100) -> list[ToolAuditEvent]:
        """Return the most N recent audit events."""
        return list(self._buffer[-limit:])

    def clear(self) -> None:
        """Clear the in-memory buffer (does not clear the file)."""
        self._buffer.clear()
