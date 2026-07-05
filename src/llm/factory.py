"""LLM factory — creates adapters from provider name."""
import os
from pathlib import Path
from typing import Any, Optional

from .base import BaseLLM, LLMProvider

_PROVIDER_REGISTRY: dict[LLMProvider, type[BaseLLM]] = {}
_DOTENV_PATH = Path(__file__).resolve().parent.parent.parent / ".env"
_PROVIDER_ENV_KEY = {
    LLMProvider.DEEPSEEK: "DEEPSEEK_API_KEY",
    LLMProvider.OPENAI: "OPENAI_API_KEY",
    LLMProvider.GEMINI: "GEMINI_API_KEY",
}


def _read_dotenv(key: str) -> str:
    try:
        if _DOTENV_PATH.exists():
            for line in _DOTENV_PATH.read_text("utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    if k.strip().upper() == key.upper():
                        return v.strip()
    except Exception:
        pass
    return ""


def resolve_api_key(provider: str) -> str:
    try:
        pe = LLMProvider(provider.lower())
    except ValueError:
        return ""
    if pe == LLMProvider.OLLAMA:
        return "ollama-local"
    env_var = _PROVIDER_ENV_KEY[pe]
    return os.environ.get(env_var, "") or _read_dotenv(env_var)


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


def create_llm(provider: str, model: Optional[str] = None, api_key: Optional[str] = None, stats_tracker: Any = None, **kwargs) -> BaseLLM:
    try:
        pe = LLMProvider(provider.lower())
    except ValueError:
        raise ValueError(f"Unknown provider '{provider}'")

    _lazy_load()
    if pe not in _PROVIDER_REGISTRY:
        raise RuntimeError(f"No adapter for {provider}")

    if model is None:
        defaults = {LLMProvider.DEEPSEEK: "deepseek-v4-flash", LLMProvider.OPENAI: "gpt-4o", LLMProvider.GEMINI: "gemini-2.5-flash"}
        model = defaults[pe]

    if api_key is None and pe != LLMProvider.OLLAMA:
        env_var = _PROVIDER_ENV_KEY[pe]
        api_key = os.environ.get(env_var, "") or _read_dotenv(env_var)
        if not api_key:
            raise ValueError(f"No API key for {provider}. Set {env_var} in .env")

    thinking = kwargs.pop("thinking", None)
    adapter = _PROVIDER_REGISTRY[pe]
    return adapter(model=model, api_key=api_key, thinking=thinking, stats_tracker=stats_tracker, **kwargs)
