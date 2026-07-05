"""OpenAI adapter."""
import time
from typing import Any, AsyncIterator, Optional

from openai import AsyncOpenAI, APIStatusError
from .base import BaseLLM, LLMProvider, LLMResponse, Message, ToolDefinition


class OpenAIAdapter(BaseLLM):
    provider = LLMProvider.OPENAI

    def __init__(self, model="gpt-4o", api_key=None, thinking=None, stats_tracker=None):
        super().__init__(model=model, api_key=api_key, stats_tracker=stats_tracker)
        self._client = AsyncOpenAI(api_key=api_key)

    async def chat(self, messages, tools=None, temperature=0.7, max_tokens=4096) -> LLMResponse:
        t0 = time.monotonic()
        formatted = [m.to_dict() for m in messages]
        kwargs = dict(model=self.model, messages=formatted, temperature=temperature, max_tokens=max_tokens)
        if tools and self.supports_tools():
            formatted = []
            for t in tools:
                if isinstance(t, dict):
                    formatted.append(t)
                else:
                    formatted.append({"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.parameters}})
            kwargs["tools"] = formatted

        try:
            resp = await self._client.chat.completions.create(**kwargs)
        except APIStatusError as e:
            raise type(e)(f"[{e.status_code}] {e.message}", response=e.response, body=e.body) from e

        choice = resp.choices[0]

        # Parse tool_calls from response
        tool_calls = None
        if getattr(choice.message, "tool_calls", None):
            tool_calls = []
            for tc in choice.message.tool_calls:
                import json as _json
                try:
                    args = _json.loads(tc.function.arguments) if isinstance(tc.function.arguments, str) else tc.function.arguments
                except (_json.JSONDecodeError, TypeError):
                    args = {"_raw": tc.function.arguments}
                tool_calls.append({
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": args},
                })

        result = LLMResponse(
            content=choice.message.content or "",
            tool_calls=tool_calls,
            finish_reason=choice.finish_reason or "stop",
            usage={"prompt": resp.usage.prompt_tokens, "completion": resp.usage.completion_tokens} if resp.usage else {},
        )
        self._record_usage(result, (time.monotonic() - t0) * 1000)
        return result

    async def stream_chat(self, messages, tools=None, temperature=0.7, max_tokens=4096) -> AsyncIterator[str]:
        formatted = [m.to_dict() for m in messages]
        kwargs = dict(model=self.model, messages=formatted, temperature=temperature, max_tokens=max_tokens, stream=True)
        t0 = time.monotonic()
        try:
            stream = await self._client.chat.completions.create(**kwargs)
        except APIStatusError as e:
            raise type(e)(f"[{e.status_code}] {e.message}", response=e.response, body=e.body) from e

        usage = {"prompt": 0, "completion": 0}
        async for chunk in stream:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
            if chunk.usage:
                usage = {"prompt": chunk.usage.prompt_tokens, "completion": chunk.usage.completion_tokens}
        self._record_usage(LLMResponse(content="", usage=usage), (time.monotonic() - t0) * 1000)

    def supports_tools(self) -> bool: return True
