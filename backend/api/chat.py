"""Chat API — SSE stream with multi-LLM support + tool calling (MVP Phase 2)."""
from __future__ import annotations

import json
import time
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse
from loguru import logger

from backend.config import settings
from src.core.message import Message, Role
from src.tools import ToolRegistry, ReadFileTool, ListDirTool, SearchContentTool, GitStatusTool, GitDiffTool, GitLogTool, GitBranchTool
from src.governance import GovernanceGate, AuditLogger, ToolAuditEvent

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    message: str
    provider: str = "deepseek"
    model: str = ""
    system_prompt: str = "You are a helpful AI assistant. Respond in the same language as the user."
    temperature: float = 0.7
    max_tokens: int = 4096
    history: list[dict] = []


# ── Tool registry singleton ──

_tool_registry: ToolRegistry | None = None
_gate: GovernanceGate | None = None
_audit: AuditLogger | None = None


def _get_tool_registry() -> ToolRegistry:
    global _tool_registry
    if _tool_registry is None:
        r = ToolRegistry()
        r.register(ReadFileTool(workspace="."))
        r.register(ListDirTool(workspace="."))
        r.register(SearchContentTool(workspace="."))
        r.register(GitStatusTool(workspace="."))
        r.register(GitDiffTool(workspace="."))
        r.register(GitLogTool(workspace="."))
        r.register(GitBranchTool(workspace="."))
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
            tool_call_id=h.get("tool_call_id"),
            name=h.get("name"),
        ))
    flat.append(Message.user(req.message))
    return flat


@router.get("/providers")
async def list_providers():
    return {
        "deepseek": {
            "label": "DeepSeek",
            "models": [("deepseek-v4-flash", "DeepSeek V4 Flash"), ("deepseek-chat", "DeepSeek Chat")],
            "dynamic": False,
        },
        "openai": {
            "label": "OpenAI",
            "models": [("gpt-4o", "GPT-4o"), ("gpt-4o-mini", "GPT-4o Mini")],
            "dynamic": False,
        },
        "gemini": {
            "label": "Gemini",
            "models": [("gemini-2.5-pro", "Gemini 2.5 Pro"), ("gemini-2.5-flash", "Gemini 2.5 Flash")],
            "dynamic": False,
        },
    }


@router.post("/stream")
async def chat_stream(req: ChatRequest):
    provider = req.provider
    model = req.model

    from src.llm.factory import create_llm, resolve_api_key

    api_key = resolve_api_key(provider)
    if not api_key:
        raise HTTPException(400, f"No API key for {provider}. Set in .env")

    try:
        llm = create_llm(provider=provider, model=model or None, api_key=api_key)
    except Exception as e:
        raise HTTPException(500, f"Failed to create LLM adapter: {e}")

    registry = _get_tool_registry()
    gate = _get_governance_gate()
    audit = _get_audit_logger()

    async def event_generator():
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
                        result = gate.check(
                            tool_name=tool_name,
                            params=params,
                            risk_level=tool.risk_level,
                            caller_role="user",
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
                            yield _make_tool_event("tool_blocked", {
                                "name": tool_name,
                                "params": params,
                                "reason": result.reason,
                            })
                            continue

                        # ── Execute tool ──
                        yield _make_tool_event("tool_call", {
                            "id": tc.get("id", ""),
                            "name": tool_name,
                            "params": params,
                        })

                        t0 = time.monotonic()
                        tool_result = await registry.execute(tool_name, params)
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
                        asst_tc = {
                            "id": tc["id"],
                            "type": "function",
                            "function": {
                                "name": tool_name,
                                "arguments": json.dumps(params, ensure_ascii=False),
                            },
                        }
                        messages.append(Message(
                            role=Role.ASSISTANT,
                            content="",
                            tool_calls=[asst_tc],
                        ))
                        messages.append(Message(
                            role=Role.TOOL,
                            content=json.dumps(tool_result.data, ensure_ascii=False) if tool_result.success else tool_result.error,
                            tool_call_id=tc["id"],
                        ))

                    # Clear tools after first round — don't re-trigger
                    tools_defs = None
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


def _safe_log_error(msg: str, exc: Exception) -> None:
    """Log error without leaking API keys from exception messages."""
    safe = str(exc)
    # Strip potential API key patterns (sk-..., AIza..., etc.)
    import re as _re
    safe = _re.sub(r'(sk-[A-Za-z0-9_-]{10,})', 'sk-***REDACTED***', safe)
    safe = _re.sub(r'(AIza[A-Za-z0-9_-]{20,})', 'AIza***REDACTED***', safe)
    logger.error(f"{msg}: {safe}")


def _make_tool_event(event_type: str, data: dict) -> dict:
    return {"event": event_type, "data": json.dumps(data, ensure_ascii=False, default=str)}
