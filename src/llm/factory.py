"""LLM factory — creates adapters from provider name."""
import os
from pathlib import Path
from typing import Any, Optional
from dotenv import load_dotenv

from .base import BaseLLM, LLMProvider

_PROVIDER_REGISTRY: dict[LLMProvider, type[BaseLLM]] = {}
_PROVIDER_ENV_KEY = {
    LLMProvider.DEEPSEEK: "DEEPSEEK_API_KEY",
    LLMProvider.OPENAI: "OPENAI_API_KEY",
    LLMProvider.GEMINI: "GEMINI_API_KEY",
}

# Load .env once at import time so os.environ always has the keys
_DOTENV_PATH = Path(__file__).resolve().parent.parent.parent / ".env"
if _DOTENV_PATH.exists():
    load_dotenv(dotenv_path=_DOTENV_PATH)


def resolve_api_key(provider: str) -> str:
    try:
        pe = LLMProvider(provider.lower())
    except ValueError:
        return ""
    if pe == LLMProvider.OLLAMA:
        return "ollama-local"
    env_var = _PROVIDER_ENV_KEY[pe]
    return os.environ.get(env_var, "")


def _lazy_load():
    if not _PROVIDER_REGISTRY:
        from .deepseek_adapter import DeepSeekAdapter
        from .openai_adapter import OpenAIAdapter
        _PROVIDER_REGISTRY[LLMProvider.DEEPSEEK] = DeepSeekAdapter
        _PROVIDER_REGISTRY[LLMProvider.OPENAI] = OpenAIAdapter
        try:
            from .gemini_adapter import GeminiAdapter
            _PROVIDER_REGISTRY[LLMProvider.GEMINI] = GeminiAdapter
        except ImportError:
            pass


def create_llm(provider: str, model: Optional[str] = None, api_key: Optional[str] = None, stats_tracker: Any = None, **kwargs) -> BaseLLM:  # noqa: E501
    try:
        pe = LLMProvider(provider.lower())
    except ValueError:
        raise ValueError(f"Unknown provider '{provider}'")

    _lazy_load()
    if pe not in _PROVIDER_REGISTRY:
        raise RuntimeError(f"No adapter for {provider}")

    if model is None:
        defaults = {LLMProvider.DEEPSEEK: "deepseek-v4-flash", LLMProvider.OPENAI: "gpt-4o", LLMProvider.GEMINI: "gemini-2.5-flash"}  # noqa: E501
        model = defaults[pe]

    if not api_key and pe != LLMProvider.OLLAMA:
        env_var = _PROVIDER_ENV_KEY[pe]
        api_key = os.environ.get(env_var, "")
        if not api_key:
            raise ValueError(f"No API key for {provider}. Set {env_var} in .env")

    thinking = kwargs.pop("thinking", None)
    adapter = _PROVIDER_REGISTRY[pe]
    return adapter(model=model, api_key=api_key, thinking=thinking, stats_tracker=stats_tracker, **kwargs)
