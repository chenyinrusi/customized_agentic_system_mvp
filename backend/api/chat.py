"""Chat API — SSE stream with multi-LLM support."""
from __future__ import annotations

import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse
from loguru import logger

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    message: str
    provider: str = "deepseek"
    model: str = ""
    system_prompt: str = "You are a helpful AI assistant. Respond in the same language as the user."
    temperature: float = 0.7
    max_tokens: int = 4096
    history: list[dict] = []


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

    from src.core.message import Message, Role
    llm_messages = []
    for m in req.history:
        r = Role(m.get("role", "user")) if m.get("role") in ("system", "user", "assistant", "tool") else Role.USER
        llm_messages.append(Message(role=r, content=m.get("content", "")))
    llm_messages.append(Message.system(req.system_prompt) if not req.history else Message.user(req.message))
    # Simpler: system at top, history, then current
    flat = [Message.system(req.system_prompt)]
    for h in req.history:
        r = Role(h.get("role", "user")) if h.get("role") in ("system", "user", "assistant") else Role.USER
        flat.append(Message(role=r, content=h.get("content", "")))
    flat.append(Message.user(req.message))

    async def event_generator():
        full = ""
        try:
            async for chunk in llm.stream_chat(messages=flat, temperature=req.temperature, max_tokens=req.max_tokens):
                if chunk:
                    full += chunk
                    yield {"event": "text", "data": json.dumps({"content": chunk})}
            yield {"event": "done", "data": json.dumps({"content": full})}
        except Exception as e:
            logger.error(f"Chat stream error: {e}")
            yield {"event": "error", "data": json.dumps({"error": str(e)})}

    return EventSourceResponse(event_generator())
