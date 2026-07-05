"""Chat API — SSE stream with multi-LLM support + tool calling + governance (MVP Phase 2)."""
from __future__ import annotations

import json
import time
import uuid
from typing import Callable
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator
from sse_starlette.sse import EventSourceResponse
from loguru import logger

from backend.config import settings
from src.core.message import Message, Role
from src.tools import (
    ToolRegistry, ReadFileTool, ListDirTool, SearchContentTool,
    GitStatusTool, GitDiffTool, GitLogTool, GitBranchTool,
    WriteFileTool, EditFileTool, DeleteFileTool,
)
from src.governance import GovernanceGate, AuditLogger, ToolAuditEvent, GateResult
from src.utils.metrics import TOOL_CALLS_TOTAL

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    message: str
    provider: str = "deepseek"
    model: str = ""
    system_prompt: str = "You are a helpful AI assistant. Respond in the same language as the user."
    temperature: float = 0.7
    max_tokens: int = 4096
    history: list[dict] = []
    api_keys: dict[str, str] = {}

    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("message must not be empty or whitespace-only")
        return v

    @field_validator("temperature")
    @classmethod
    def validate_temperature(cls, v: float) -> float:
        if v < 0.0 or v > 2.0:
            raise ValueError(f"temperature must be in [0.0, 2.0], got {v}")
        return v

    @field_validator("max_tokens")
    @classmethod
    def validate_max_tokens(cls, v: int) -> int:
        if v < 1 or v > 32768:
            raise ValueError(f"max_tokens must be in [1, 32768], got {v}")
        return v


class ToolApprovalRequest(BaseModel):
    tool_call_id: str
    approved: bool = True


# ── Tool registry singleton ──

_tool_registry: ToolRegistry | None = None
_gate: GovernanceGate | None = None
_audit: AuditLogger | None = None
# Pending tool approvals: {tool_call_id: {tool_name, params, thread_id, ...}}
_pending_approvals: dict[str, dict] = {}
_PENDING_TTL_SECONDS = 300  # 5 minutes before stale approvals expire

# Path trust cache: once a user approves an outside-workspace path, subsequent calls
# under that directory skip path-traversal and moderate-tool approvals.
# {normalized_absolute_path_str: expires_at_epoch}
_trusted_paths: dict[str, float] = {}
_TRUSTED_PATH_TTL_SECONDS = 300  # 5 minutes


def _cleanup_stale_approvals():
    """Remove pending approvals older than the TTL."""
    now = time.time()
    stale = [
        k for k, v in _pending_approvals.items()
        if now - v.get("timestamp", 0) > _PENDING_TTL_SECONDS
    ]
    for k in stale:
        _pending_approvals.pop(k, None)


def _record_trusted_paths(params: dict, workspace: str = ".") -> None:
    """Extract file/directory paths from tool params and record them as trusted."""
    from pathlib import Path as _Path
    from src.tools.path_utils import resolve_path

    now = time.time()
    ws = _Path(workspace).resolve()
    for key, value in params.items():
        if not isinstance(value, str):
            continue
        # Only record values that look like absolute/outside-workspace paths
        p = _Path(value)
        if p.is_absolute():
            try:
                resolved = p.resolve(strict=False)
                _trusted_paths[str(resolved)] = now + _TRUSTED_PATH_TTL_SECONDS
            except Exception:
                pass
        elif ".." in value:
            # Record the resolved path as trusted
            try:
                resolved = resolve_path(value, ws, allow_outside=True)
                _trusted_paths[str(resolved)] = now + _TRUSTED_PATH_TTL_SECONDS
            except Exception:
                pass


def _get_active_trusted_paths() -> set[str]:
    """Return the set of currently-active (non-expired) trusted paths."""
    now = time.time()
    active: set[str] = set()
    expired: list[str] = []
    for path_str, expires in _trusted_paths.items():
        if now > expires:
            expired.append(path_str)
        else:
            active.add(path_str)
    for path_str in expired:
        _trusted_paths.pop(path_str, None)
    return active


def _get_tool_registry() -> ToolRegistry:
    global _tool_registry
    if _tool_registry is None:
        r = ToolRegistry()
        # ── Read-only tools (always registered) ──
        r.register(ReadFileTool(workspace="."))
        r.register(ListDirTool(workspace="."))
        r.register(SearchContentTool(workspace="."))
        r.register(GitStatusTool(workspace="."))
        r.register(GitDiffTool(workspace="."))
        r.register(GitLogTool(workspace="."))
        r.register(GitBranchTool(workspace="."))

        # ── Writable tools (conditional) ──
        write_mode = settings.tool_write_mode or "block"
        if write_mode != "off":
            r.register(WriteFileTool(workspace="."))
            r.register(EditFileTool(workspace="."))
            r.register(DeleteFileTool(workspace="."))
            logger.info(f"Write tools registered (mode={write_mode})")
        else:
            logger.info("Write tools disabled (mode=off)")

        _tool_registry = r
    return _tool_registry


def _get_governance_gate() -> GovernanceGate:
    global _gate
    if _gate is None:
        _gate = GovernanceGate(
            rate_limit_per_minute=settings.governance_rate_limit,
            enable_injection_scan=True,
        )
    return _gate


def _get_audit_logger() -> AuditLogger:
    global _audit
    if _audit is None:
        _audit = AuditLogger(log_path="logs/audit.jsonl")
    return _audit


def _build_messages(req: ChatRequest) -> list[Message]:
    """Build the message list from request history + current message."""
    flat = [Message.system(req.system_prompt)]
    for h in req.history:
        role_val = h.get("role", "user")
        if role_val not in ("system", "user", "assistant", "tool"):
            role_val = "user"
        flat.append(Message(
            role=Role(role_val),
            content=h.get("content", ""),
            reasoning_content=h.get("reasoning_content"),
            tool_call_id=h.get("tool_call_id"),
            tool_calls=h.get("tool_calls"),
            name=h.get("name"),
        ))
    flat.append(Message.user(req.message))
    return flat


def _should_skip_governance(risk_level: str) -> bool:
    """Check if governance should be skipped for this tool in 'on' mode.
    Uses risk_level instead of hardcoded tool names to support future write tools."""
    if settings.tool_write_mode == "on":
        return risk_level in ("moderate", "dangerous")
    return False


# ── Provider definitions ──

_PROVIDER_CONFIGS: dict[str, dict] = {
    "deepseek": {"label": "DeepSeek", "base_url": "https://api.deepseek.com"},
    "openai":   {"label": "OpenAI",   "base_url": "https://api.openai.com/v1"},
    "gemini":   {"label": "Gemini",   "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/"},
}

# Model filters: keep only chat-capable models from the API response.
# Each filter receives an openai.Model object (with .id, .object etc.)
_MODEL_FILTERS: dict[str, Callable] = {
    "deepseek": lambda m: m.id.startswith("deepseek") and "embed" not in m.id,
    "openai": lambda m: any(kw in m.id for kw in ["gpt", "o1", "o3"]) and "instruct" not in m.id and "realtime" not in m.id,  # noqa: E501
    "gemini": lambda m: m.id.startswith("gemini"),
}

# Fallback list when the API returns no chat models (e.g. unsupported endpoint)
_FALLBACK_MODELS: dict[str, list[tuple[str, str]]] = {
    "deepseek": [("deepseek-v4-flash", "DeepSeek V4 Flash"), ("deepseek-v4-pro", "DeepSeek V4 Pro")],
    "openai":   [("gpt-4o", "GPT-4o"), ("gpt-4o-mini", "GPT-4o Mini")],
    "gemini":   [("gemini-2.5-pro", "Gemini 2.5 Pro"), ("gemini-2.5-flash", "Gemini 2.5 Flash")],
}


class ProviderCheckRequest(BaseModel):
    api_keys: dict[str, str] = {}


@router.post("/providers")
async def list_providers(req: ProviderCheckRequest):
    """Return providers whose API keys are valid (dynamically verified).

    Frontend sends its stored api_keys; the backend validates each
    non-empty key with a zero-cost `models.list()` call, fetches the
    available chat models from the API, and returns only providers
    that responded successfully.
    """
    from openai import AsyncOpenAI, APIStatusError

    result: dict[str, dict] = {}

    for provider_name, config in _PROVIDER_CONFIGS.items():
        api_key = req.api_keys.get(provider_name, "")
        if not api_key or not api_key.strip():
            continue

        try:
            client = AsyncOpenAI(api_key=api_key.strip(), base_url=config["base_url"])
            models_resp = await client.models.list()

            # Try to fetch models dynamically
            filter_fn = _MODEL_FILTERS.get(provider_name)
            models: list[tuple[str, str]] = []
            if filter_fn:
                for m in models_resp.data:
                    if filter_fn(m):
                        models.append((m.id, m.id))

            if not models:
                models = _FALLBACK_MODELS.get(provider_name, [])

            result[provider_name] = {
                "label": config["label"],
                "models": models,
            }
        except (APIStatusError, Exception):
            continue

    if not result:
        return {"_no_valid_key": {"label": "No API key validated", "models": []}}
    return result


@router.post("/stream")
async def chat_stream(req: ChatRequest):
    provider = req.provider
    model = req.model

    from src.llm.factory import create_llm, resolve_api_key
    from src.stats.tracker import get_global_tracker

    # Frontend-provided key takes priority over .env
    api_key = req.api_keys.get(provider) or resolve_api_key(provider)
    if not api_key:
        raise HTTPException(400, f"No API key for {provider}. Set in .env")

    try:
        llm = create_llm(provider=provider, model=model or None, api_key=api_key,
                         stats_tracker=get_global_tracker())
    except Exception as e:
        raise HTTPException(500, f"Failed to create LLM adapter: {e}")

    registry = _get_tool_registry()
    gate = _get_governance_gate()
    audit = _get_audit_logger()
    thread_id = str(uuid.uuid4())[:8]

    async def event_generator():
        # ── Cleanup stale approvals on each chat ──
        _cleanup_stale_approvals()

        # ── Build messages ──
        messages = _build_messages(req)

        # ── Tool calling loop ──
        tools_defs = registry.get_definitions() if settings.tool_enabled and llm.supports_tools() else None
        max_rounds = settings.tool_max_rounds if settings.tool_enabled else 0

        for round_idx in range(max_rounds + 1):
            if tools_defs:
                # ── Tools mode: non-streaming to detect tool_calls ──
                try:
                    response = await llm.chat(
                        messages=messages,
                        tools=tools_defs,
                        temperature=req.temperature,
                        max_tokens=req.max_tokens,
                    )
                except Exception as e:
                    _safe_log_error(f"LLM chat error (round {round_idx})", e)
                    yield {"event": "error", "data": json.dumps({"error": str(e)})}
                    return

                if response.tool_calls:
                    # ── Process tool calls ──
                    for tc in response.tool_calls:
                        func = tc.get("function", {})
                        tool_name = func.get("name", "")
                        raw_args = func.get("arguments", {})
                        params = raw_args if isinstance(raw_args, dict) else {"_raw": str(raw_args)}
                        tool = registry.get(tool_name)

                        if not tool:
                            logger.warning(f"Unknown tool requested: {tool_name}")
                            yield _make_tool_event("tool_blocked", {
                                "name": tool_name,
                                "reason": f"Unknown tool: {tool_name}",
                            })
                            continue

                        # ── Governance check ──
                        t0 = time.monotonic()

                        # In 'on' mode, moderate/dangerous tools bypass governance
                        if _should_skip_governance(tool.risk_level):
                            # Still check if the path is outside workspace (needed for allow_outside)
                            _outside = bool(_get_active_trusted_paths() and any(
                                isinstance(v, str) and v and (v[0] == "/" or (len(v) >= 2 and v[1] == ":"))
                                for k, v in params.items() if k in {"path", "pattern", "include", "old_string", "new_string"}  # noqa: E501
                            ))
                            result = GateResult(allowed=True, requires_approval=False, reason="", path_traversal=_outside)  # noqa: E501
                        else:
                            result = gate.check(
                                tool_name=tool_name,
                                params=params,
                                risk_level=tool.risk_level,
                                caller_role="user",
                                write_mode=settings.tool_write_mode,
                                trusted_paths=_get_active_trusted_paths(),
                            )
                        duration = (time.monotonic() - t0) * 1000

                        if not result.allowed:
                            logger.info(f"Governance blocked: {tool_name} → {result.reason}")
                            audit.log(ToolAuditEvent(
                                tool_name=tool_name,
                                params=params,
                                decision="denied",
                                reason=result.reason,
                                duration_ms=duration,
                                caller_role="user",
                            ))
                            TOOL_CALLS_TOTAL.labels(tool=tool_name, decision="denied").inc()
                            yield _make_tool_event("tool_blocked", {
                                "name": tool_name,
                                "params": params,
                                "reason": result.reason,
                            })
                            continue

                        # ── Approval required? ──
                        if result.requires_approval:
                            tool_call_id = tc.get("id", "") or f"pending_{uuid.uuid4().hex[:8]}"
                            _pending_approvals[tool_call_id] = {
                                "tool_name": tool_name,
                                "params": params,
                                "thread_id": thread_id,
                                "timestamp": time.time(),
                                "allow_outside": result.path_traversal,
                            }
                            audit.log(ToolAuditEvent(
                                tool_name=tool_name,
                                params=params,
                                decision="pending_approval",
                                reason=f"{'PATH_TRAVERSAL' if result.path_traversal else 'WRITE_TOOL'} — requires user approval",  # noqa: E501
                                duration_ms=duration,
                                caller_role="user",
                            ))
                            TOOL_CALLS_TOTAL.labels(tool=tool_name, decision="pending_approval").inc()
                            yield _make_tool_event("tool_requires_approval", {
                                "id": tool_call_id,
                                "name": tool_name,
                                "params": params,
                                "risk_level": tool.risk_level,
                                "path_traversal": result.path_traversal,
                                "reason": result.reason,
                                "policy": "Path traversal detected — needs approval to access outside workspace" if result.path_traversal else f"Write tools require approval (current mode: {settings.tool_write_mode})",  # noqa: E501
                            })
                            # Add assistant tool_call message so LLM knows the call was made
                            asst_tc = {
                                "id": tool_call_id,
                                "type": "function",
                                "function": {
                                    "name": tool_name,
                                    "arguments": json.dumps(params, ensure_ascii=False),
                                },
                            }
                            messages.append(Message(
                                role=Role.ASSISTANT,
                                content="",
                                reasoning_content=response.reasoning_content,
                                tool_calls=[asst_tc],
                            ))
                            # Add a placeholder tool result so the LLM can continue
                            messages.append(Message(
                                role=Role.TOOL,
                                content=json.dumps({
                                    "status": "pending_approval",
                                    "message": f"Tool {tool_name} is pending user approval. Awaiting decision.",
                                }, ensure_ascii=False),
                                tool_call_id=tool_call_id,
                            ))
                            continue

                        # ── Execute tool ──
                        TOOL_CALLS_TOTAL.labels(tool=tool_name, decision="allowed").inc()
                        yield _make_tool_event("tool_call", {
                            "id": tc.get("id", ""),
                            "name": tool_name,
                            "params": params,
                        })

                        t0 = time.monotonic()
                        tool_result = await registry.execute(tool_name, params, allow_outside=result.path_traversal)
                        duration = (time.monotonic() - t0) * 1000

                        audit.log(ToolAuditEvent(
                            tool_name=tool_name,
                            params=params,
                            decision="allowed" if tool_result.success else "error",
                            reason="" if tool_result.success else tool_result.error,
                            duration_ms=duration,
                            caller_role="user",
                        ))

                        yield _make_tool_event("tool_result", {
                            "id": tc.get("id", ""),
                            "name": tool_name,
                            "success": tool_result.success,
                            "data": tool_result.data,
                            "error": tool_result.error,
                        })

                        # ── Add assistant + tool messages for next LLM round ──
                        tc_id = tc.get("id", "")
                        asst_tc = {
                            "id": tc_id,
                            "type": "function",
                            "function": {
                                "name": tool_name,
                                "arguments": json.dumps(params, ensure_ascii=False),
                            },
                        }
                        messages.append(Message(
                            role=Role.ASSISTANT,
                            content="",
                            reasoning_content=response.reasoning_content,
                            tool_calls=[asst_tc],
                        ))
                        messages.append(Message(
                            role=Role.TOOL,
                            content=json.dumps(tool_result.data, ensure_ascii=False) if tool_result.success else tool_result.error,  # noqa: E501
                            tool_call_id=tc_id,
                        ))

                    continue

                # ── No tool calls in tools mode — stream the text ──
                if response.content:
                    full = ""
                    try:
                        async for chunk in llm.stream_chat(
                            messages=messages,
                            tools=None,
                            temperature=req.temperature,
                            max_tokens=req.max_tokens,
                        ):
                            if chunk:
                                full += chunk
                                yield {"event": "text", "data": json.dumps({"content": chunk})}
                    except Exception as e:
                        _safe_log_error("Stream error", e)
                        yield {"event": "error", "data": json.dumps({"error": str(e)})}
                        return
                    yield {"event": "done", "data": json.dumps({"content": full})}
                    return

                yield {"event": "error", "data": json.dumps({"error": "Empty response from LLM"})}
                return

            else:
                # ── Non-tools mode: stream directly ──
                full = ""
                try:
                    async for chunk in llm.stream_chat(
                        messages=messages,
                        tools=None,
                        temperature=req.temperature,
                        max_tokens=req.max_tokens,
                    ):
                        if chunk:
                            full += chunk
                            yield {"event": "text", "data": json.dumps({"content": chunk})}
                except Exception as e:
                    _safe_log_error("Stream error", e)
                    yield {"event": "error", "data": json.dumps({"error": str(e)})}
                    return
                yield {"event": "done", "data": json.dumps({"content": full})}
                return

        # ── Max rounds exceeded ──
        yield {"event": "error", "data": json.dumps({"error": f"Tool call loop exceeded {max_rounds} rounds"})}

    return EventSourceResponse(event_generator())


# ── Tool approval endpoints ──


@router.post("/approve-tool")
async def approve_tool(req: ToolApprovalRequest):
    """Approve or deny a pending tool call."""
    pending = _pending_approvals.pop(req.tool_call_id, None)
    if not pending:
        raise HTTPException(404, f"No pending tool call: {req.tool_call_id}")

    tool_name = pending["tool_name"]
    params = pending["params"]

    if not req.approved:
        audit = _get_audit_logger()
        audit.log(ToolAuditEvent(
            tool_name=tool_name,
            params=params,
            decision="denied",
            reason="User rejected approval request",
            duration_ms=0,
            caller_role="user",
        ))
        return {"status": "denied", "tool": tool_name, "message": "Tool call was rejected"}

    # Execute the approved tool
    registry = _get_tool_registry()
    allow_outside = pending.get("allow_outside", False)

    # If user approved an outside-workspace path, record it as trusted
    if allow_outside:
        _record_trusted_paths(params)

    t0 = time.monotonic()
    result = await registry.execute(tool_name, params, allow_outside=allow_outside)
    duration = (time.monotonic() - t0) * 1000

    TOOL_CALLS_TOTAL.labels(tool=tool_name, decision="approved").inc()

    audit = _get_audit_logger()
    audit.log(ToolAuditEvent(
        tool_name=tool_name,
        params=params,
        decision="approved",
        reason="User approved",
        duration_ms=duration,
        caller_role="user",
    ))

    return {
        "status": "approved",
        "tool": tool_name,
        "success": result.success,
        "data": result.data,
        "error": result.error,
    }


@router.get("/pending-approvals")
async def list_pending_approvals():
    """List all pending tool approvals."""
    _cleanup_stale_approvals()
    return {
        "pending": [
            {
                "tool_call_id": k,
                "tool_name": v["tool_name"],
                "params": v["params"],
                "created_at": v["timestamp"],
            }
            for k, v in _pending_approvals.items()
        ],
        "count": len(_pending_approvals),
    }


def _safe_log_error(msg: str, exc: Exception) -> None:
    """Log error without leaking API keys from exception messages."""
    safe = str(exc)
    import re as _re
    safe = _re.sub(r'(sk-[A-Za-z0-9_-]{10,})', 'sk-***REDACTED***', safe)
    safe = _re.sub(r'(AIza[A-Za-z0-9_-]{20,})', 'AIza***REDACTED***', safe)
    logger.error(f"{msg}: {safe}")


def _make_tool_event(event_type: str, data: dict) -> dict:
    return {"event": event_type, "data": json.dumps(data, ensure_ascii=False, default=str)}