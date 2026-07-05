"""Backend config — single source from .env"""
from __future__ import annotations
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = 8020
    llm_provider: str = "deepseek"
    llm_model: str = "deepseek-v4-flash"
    deepseek_api_key: str | None = None
    gemini_api_key: str | None = None
    openai_api_key: str | None = None
    agent_api_key: str | None = None
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    log_level: str = "INFO"
    log_file: str = "logs/agent.log"

    # ── Governance & tools (MVP Phase 2) ──
    tool_enabled: bool = True
    governance_rbac: bool = True
    governance_rate_limit: int = 10
    governance_require_approval: bool = False
    tool_max_rounds: int = 5
    tool_write_mode: str = "block"   # "off" | "block" | "approval" | "on"

    model_config = SettingsConfigDict(env_file=".env", extra="allow")


settings = Settings()
