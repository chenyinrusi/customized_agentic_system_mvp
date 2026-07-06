# Changelog

All notable changes to the Customized Agentic System MVP.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

---

## [0.5.0] — 2026-07-06

### Added
- **System Prompt Overhaul**: tighter system prompt instructs AI to act immediately after tool results, never ask for permission (#2125f3e)
- **Multi-round Tool Calling**: LLM can now call tools across multiple rounds within a single conversation turn (#aa77968)
- **Path Trust Cache**: approve an outside-workspace path once, skip subsequent traversal + moderate approvals for 5 minutes (#f3773fe)
- **delete_file Tool**: permanently delete files or empty directories, with rmdir support for empty dirs (#d4b43f4, #48deffa)
- **Windows Path Support**: system prompt clarifies AI runs on user's machine, can access any path including Windows absolute paths (#4589056)

### Fixed
- `_build_messages` now correctly includes `tool_calls` and `reasoning_content` fields (#2568e57, #fab0cd3)
- Tool call chain reconstruction in continuation history (#656f415, #ecfd269)
- Duplicate tool approval calls causing 404 errors (#fb4e216)
- Resolved approval cards now hidden with auto-continue after approval (#346daf5)
- Template literal escaping bug in frontend (#87d8ca3)
- Path-traversal approval extended to cover absolute paths (D:\, /) (#17e7dec)
- Pass `allow_outside=True` when executing tools on trusted outside-workspace paths (#2188040)

### Changed
- Cleaned up stale docs, screenshots, and pytest cache (#3354b65)

---

## [0.5.0] — 2026-07-05

### Added
- **Dynamic Model List**: model selection populated from live API response instead of hardcoded list (#64aeb80, #b726928)
- **Provider Detection**: dynamic provider detection via API key validation (#b726928)
- **Model Name Display**: model name shown on assistant messages for switching feedback (#4fe5619)
- **Frontend API Key Settings**: users can configure DeepSeek/OpenAI/Gemini keys from the UI (#5c7cb8e) with loadApiKeys/saveApiKeys unit tests (#fe6e7ec)
- **Streaming Stats Backend**: streaming-based JSONL reader with frontend pagination (#be9aff7)
- **Writable Tools + Approval Flow**: `write_file`, `edit_file`, `delete_file` with governance approval system (v0.4.0, #f1a34df)
- **Chat History Persistence**: localStorage-based multi-session support with collapsible sidebar, new/delete chat (v0.3.0, #6faca85)
- **Settings Page**: temperature slider, max tokens, system prompt editor (v0.4.0, #f1a34df)
- **Governance + Tool Calling**: 7 read-only tools + governance gate (RBAC, rate limiting, injection scan) + audit logging (v0.2.0, #fe7d091)
- **API Key Authentication**: middleware with frontend auth UI (#b7b41a8)
- **Observability**: Prometheus metrics, trace ID middleware, loguru logging (#b78d3d5)
- **Path Traversal Approval**: users can approve tool access outside workspace (#21a5c66)
- **English Documentation**: README, ROADMAP, SECURITY in English (#b78d3d5)
- **Docker Compose**: one-command deployment with backend + frontend

### Fixed
- Frontend SSE parser breaks on `\r\n` line endings (#9173960)
- Double session creation + stale approvals cleanup (#e2fc7be)
- `restart.bat` now uses `run_backend.py` to bypass system AGENT_API_KEY (#b6ed5c7)
- Factory empty-string API key defense (#5c7cb8e)
- Comprehensive code review: version bump, path_utils extraction, Gemini docs, stats tracker wiring, ContextVar fix (#56b14ab)
- Empty message validation, negative max_lines/count, boundary hardening (#98e6361)
- Deduplicated LLM adapters, 80+20 tests passing (#589bf09)
- Pydantic model_config, dotenv loading, SSE parser (#5bb602d)
- Message dedup, version bump, Gemini adapter (#41a0f3b)
- CSS/PostCSS build, next.config ESM syntax (#c8acc93)

### Security
- 7-angle security review: path jail for git tools, log sanitization, CORS hardening (#bd16701)

### Changed
- Pre-flight `chat()` call skipped when tools disabled, improving performance (#9922b4a)
- Phase 2 governance design documented (#3a340fb)
- README, ROADMAP, SECURITY updated for Phase 2 (#8239ff8)

---

## [0.1.0] — 2026-07-05

### Added
- Initial MVP release: Chat (SSE streaming, multi-model) + Stats (dashboard, trends, budget) (#91cf19c)
- Multi-LLM support: DeepSeek V4 Flash, GPT-4o, Gemini
- Comprehensive user guide with setup instructions, API key guide, troubleshooting (#eea2df5)
- 75+ tests (unit + integration) across core, governance, tools, and API layers
