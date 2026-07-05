"""Governance Gate — RBAC + rate limiting + injection scan + approval gate."""
from __future__ import annotations

import re
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class GateResult:
    """Result of a governance gate check."""
    allowed: bool
    reason: str = ""
    requires_approval: bool = False
    path_traversal: bool = False

    def to_dict(self) -> dict:
        return {
            "allowed": self.allowed,
            "reason": self.reason,
            "requires_approval": self.requires_approval,
            "path_traversal": self.path_traversal,
        }


# ── RBAC permissions matrix ──
# HARDCODED_MARKER: MVP Phase 2 — 3 roles, tool risk-level based access  # noqa: E501
_ROLE_PERMISSIONS: dict[str, list[str]] = {
    "user": ["safe"],                          # user can only call safe tools
    "developer": ["safe", "moderate"],          # developer can call safe + moderate
    "admin": ["safe", "moderate", "dangerous"],  # admin can call everything
}

# ── Injection scan patterns (block outright) ──
_INJECTION_PATTERNS: list[re.Pattern] = [
    re.compile(r";\s*(rm|del|shutdown|format|mkfs)", re.I),
    re.compile(r"\|\s*(rm|del|shutdown)", re.I),
    re.compile(r"\$\(.*\)"),                # shell substitution
]

# ── Path traversal pattern (→ requires_approval, not block) ──
_PATH_TRAVERSAL_PATTERN: re.Pattern = re.compile(r"\.\.(\\|/)")

# ── Absolute path patterns (→ requires_approval, not block) ──
_ABSOLUTE_PATH_PATTERNS: list[re.Pattern] = [
    re.compile(r"^[A-Za-z]:[\\/]"),    # Windows absolute: D:\ or C:/
    re.compile(r"^/"),                  # Unix absolute: /etc/passwd
]

# ── Parameter keys that accept paths ──
_PATH_KEYS = frozenset({"path", "pattern", "include", "old_string", "new_string"})


def _is_path_under_trusted(path_str: str, trusted_paths: set[str]) -> bool:
    """Check if path_str is equal to or under any of the trusted directory paths."""
    try:
        p = Path(path_str).resolve()
    except Exception:
        return False
    for tp_str in trusted_paths:
        tp = Path(tp_str)
        try:
            p.relative_to(tp)
            return True
        except ValueError:
            try:
                p.parent.relative_to(tp)
                return True
            except ValueError:
                pass
    return False


def _any_path_in_params_trusted(params: dict[str, Any], trusted_paths: set[str]) -> bool:
    """Check if any path-like parameter value falls under a trusted path."""
    for key, value in params.items():
        if isinstance(value, str) and key in _PATH_KEYS:
            if _is_path_under_trusted(value, trusted_paths):
                return True
    return False


class GovernanceGate:
    """Tool call governance gate — RBAC + rate limiting + injection scan + approval gate.

    Every tool call passes through ``check()`` which returns a ``GateResult``.
    If ``allowed==False`` the call is rejected with a ``reason``.
    """

    def __init__(
        self,
        rate_limit_per_minute: int = 10,
        enable_injection_scan: bool = True,
        path_traversal_as_approval: bool = True,
    ):
        self._rate_limit_per_minute = rate_limit_per_minute
        self._enable_injection_scan = enable_injection_scan
        self._path_traversal_as_approval = path_traversal_as_approval
        # Sliding window: {role: [(timestamp, tool_name), ...]}
        self._call_log: dict[str, list[tuple[float, str]]] = defaultdict(list)

    def check(
        self,
        tool_name: str,
        params: dict[str, Any],
        risk_level: str = "safe",
        caller_role: str = "user",
        write_mode: str = "block",
        trusted_paths: set[str] | None = None,
    ) -> GateResult:
        """Run all governance checks. Order matters — cheapest checks first.

        Args:
            tool_name: Name of the tool being called
            params: Tool parameters
            risk_level: Tool risk level ("safe" | "moderate" | "dangerous")
            caller_role: Role of the caller ("user" | "developer" | "admin")
            write_mode: How to handle writable tools ("block" | "approval" | "on")
        """

        # 1. RBAC: does this role have permission for this risk level?
        allowed_levels = list(_ROLE_PERMISSIONS.get(caller_role, ["safe"]))
        # In "approval" mode, dynamically add "moderate" to user's permissions
        if write_mode == "approval" and "moderate" not in allowed_levels and risk_level == "moderate":
            allowed_levels.append("moderate")
        if risk_level not in allowed_levels:
            return GateResult(
                allowed=False,
                reason=f"RBAC_DENY: role '{caller_role}' cannot call '{risk_level}' tools",
            )

        # 2. Rate limit: sliding window per role
        now = time.monotonic()
        window_start = now - 60.0
        recent = self._call_log.get(caller_role, [])
        # Keep only calls within the window
        self._call_log[caller_role] = [(ts, n) for ts, n in recent if ts > window_start]

        role_calls_this_minute = len(self._call_log[caller_role])
        if role_calls_this_minute >= self._rate_limit_per_minute:
            return GateResult(
                allowed=False,
                reason=f"RATE_LIMIT: role '{caller_role}' exceeded {self._rate_limit_per_minute} calls/min",
            )

        # 3. Injection scan — only for path-like parameters
        if self._enable_injection_scan:
            for key, value in params.items():
                if isinstance(value, str) and key in _PATH_KEYS:
                    for pattern in _INJECTION_PATTERNS:
                        if pattern.search(value):
                            return GateResult(
                                allowed=False,
                                reason=f"INJECTION_DETECTED: parameter '{key}' contains dangerous pattern: {pattern.pattern[:60]}",  # noqa: E501
                            )

        # 4. Path traversal scan → requires_approval (not block)
        #    Trusted paths bypass path_traversal checks entirely
        has_trusted_path = bool(trusted_paths and _any_path_in_params_trusted(params, trusted_paths))
        if not has_trusted_path and self._enable_injection_scan and self._path_traversal_as_approval:
            for key, value in params.items():
                if isinstance(value, str) and key in _PATH_KEYS:
                    # 4a. Relative path traversal (../ or ..\)
                    if _PATH_TRAVERSAL_PATTERN.search(value):
                        return GateResult(
                            allowed=True,
                            requires_approval=True,
                            path_traversal=True,
                            reason=f"PATH_TRAVERSAL: parameter '{key}' contains '..' — requires approval to access outside workspace",  # noqa: E501
                        )
                    # 4b. Absolute path (D:\ or /etc/...)
                    for pat in _ABSOLUTE_PATH_PATTERNS:
                        if pat.search(value):
                            return GateResult(
                                allowed=True,
                                requires_approval=True,
                                path_traversal=True,
                                reason=f"PATH_TRAVERSAL: parameter '{key}' is an absolute path ({value[:80]}) — requires approval to access outside workspace",  # noqa: E501
                            )

        # 5. Approval gate — moderate/dangerous tools may require approval
        #    When a trusted path is involved, moderate tools are also trusted
        if has_trusted_path:
            requires_approval = risk_level in ("dangerous",)
        else:
            requires_approval = risk_level in ("moderate", "dangerous")

        # Record the call for rate limiting
        self._call_log[caller_role].append((now, tool_name))

        return GateResult(allowed=True, requires_approval=requires_approval, path_traversal=has_trusted_path)

    def get_rate_limit_remaining(self, caller_role: str = "user") -> int:
        """Return how many calls this role can still make this minute."""
        now = time.monotonic()
        window_start = now - 60.0
        recent = [(ts, n) for ts, n in self._call_log.get(caller_role, []) if ts > window_start]
        return max(0, self._rate_limit_per_minute - len(recent))