# Changelog

## v0.5.0 (2026-07-05) — Tests, English Docs, Observability

### Frontend Tests
- Vitest + @testing-library/react + jsdom configured
- 17 tests across `storage.test.ts` (session CRUD, settings, deriveTitle) and `api.test.ts` (AuthError, API key helpers)
- Test script: `npm test` (CI mode) and `npm run test:watch` (watch mode)
- New files: `frontend/vitest.config.ts`, `frontend/tests/setup.ts`

### Multi-Language Documentation
- `docs/README.en.md` — English quick-start guide (updated for v0.4.0 features)
- `docs/ROADMAP.en.md` — English roadmap with MVP checklist
- `docs/SECURITY.en.md` — English security policy with write tool protection docs

### Backend Observability
- Trace ID middleware: UUID trace_id per request, bound to loguru context, returned as `X-Trace-Id` header
- Prometheus `/metrics` endpoint (excluded from auth middleware)
- Metrics: `http_requests_total` (method/path/status), `http_request_duration_seconds` (histogram), `llm_calls_total` (provider/model), `tool_calls_total` (tool/decision)
- LLM call metrics wired into StatsTracker.record()
- Tool call metrics wired into chat.py (allowed/denied/pending_approval/approved)
- New file: `src/utils/metrics.py` — shared metric definitions

### Tech Debt (fixes)
- `backend/config.py`: Pydantic V2 `class Config` → `model_config = SettingsConfigDict(...)`
- `src/llm/factory.py`: manual `_read_dotenv` → `load_dotenv()` at import time
- `frontend/lib/api.ts`: raw line JSON parsing → standard `event:`/`data:` SSE format parser

### New Files
- `docs/README.en.md`, `docs/ROADMAP.en.md`, `docs/SECURITY.en.md`
- `frontend/vitest.config.ts`, `frontend/tests/setup.ts`, `frontend/tests/storage.test.ts`, `frontend/tests/api.test.ts`
- `src/utils/metrics.py`

### Modified Files
- `CHANGELOG.md`, `TODO.md`, `requirements.txt`, `frontend/package.json`
- `backend/main.py`, `src/stats/tracker.py`, `backend/api/chat.py`
- `src/llm/factory.py`, `backend/config.py`, `frontend/lib/api.ts`

## v0.4.0 (2026-07-05) — Writable Tools + Settings Page

### Writable Tools
- New `write_file` tool — write/overwrite files within workspace (moderate risk)
- New `edit_file` tool — string-replace edits with create_if_missing option (moderate risk)
- Both tools protected by governance RBAC: blocked for `user` role by default
- Config `tool_write_mode` controls behavior: `off` | `block` (default) | `approval` | `on`
- Approval flow: in `approval` mode, frontend shows Approve/Deny buttons for pending write tool calls
- `POST /chat/approve-tool` endpoint to approve or deny pending tool calls
- `GET /chat/pending-approvals` endpoint to list pending approvals
- Pending approvals stored in-memory with audit logging

### Settings Page
- Temperature slider (0–2, step 0.1) — persisted to localStorage
- Max Tokens slider (512–16384, step 512)
- System Prompt editor (free text, persisted)
- Settings button (gear icon) next to model selector
- Temperature/max_tokens/system_prompt passed to backend ChatRequest

### New Files
- `src/tools/write_tools.py` — WriteFileTool, EditFileTool implementations

### Modified Files
- `src/tools/__init__.py` — added WriteFileTool, EditFileTool exports
- `src/governance/gate.py` — added `write_mode` parameter to `check()` for dynamic RBAC
- `backend/config.py` — added `tool_write_mode` setting
- `backend/api/chat.py` — conditional write tool registration, approval flow, approve/deny endpoints
- `.env.example` — documented `TOOL_WRITE_MODE`
- `frontend/lib/types.ts` — added `ChatSettings`, `ToolEventType`
- `frontend/lib/api.ts` — added `approveTool`, `getPendingApprovals`, temperature/max_tokens params
- `frontend/lib/storage.ts` — added `loadSettings`, `saveSettings`
- `frontend/app/page.tsx` — settings modal, tool approval cards, settings integration

## v0.3.0 (2026-07-05) — Chat History Persistence

### Chat History
- Sessions persisted to localStorage — refresh without losing conversations
- Collapsible sidebar with session list (sorted by last updated)
- New Chat button to create fresh sessions
- Delete individual sessions with confirmation
- Auto-title generation from first user message
- Restore last active session on page load
- Provider & model preserved per-session

### New Files
- `frontend/lib/storage.ts` — localStorage persistence layer (loadHistory, saveSession, deleteSession, createSession, deriveTitle)
- `frontend/components/Sidebar.tsx` — collapsible session sidebar with New Chat, switch, delete

### Modified Files
- `frontend/lib/types.ts` — added `ChatSession`, `ChatHistoryStore` interfaces
- `frontend/app/page.tsx` — integrated session history with auto-save, session switch/create/delete callbacks, sidebar layout

## v0.2.1 (2026-07-05) — Fixes + Authentication

### Bug Fixes
- Fix duplicate user message sent to LLM (frontend history included current message + backend appended again)
- Fix version strings in `backend/main.py` from `0.1.0` to `0.2.0`
- Add missing Gemini adapter (`src/llm/gemini_adapter.py`) using Google's OpenAI-compatible endpoint

### Authentication (Phase 1)
- API Key middleware in backend: checks `X-API-Key` header against `AGENT_API_KEY` env var
- Auth disabled when `AGENT_API_KEY` is empty (backward compatible)
- Frontend: API Key input UI on Chat page, stored in localStorage
- Frontend: 401 detection in all API calls with `AuthError` class
- Stats page: auth-required message with link to Chat page

## v0.2.0 (2026-07-05) — Governance + Tool Calling

### Tools (MVP Phase 2)
- 7 read-only tools: `read_file`, `list_dir`, `search_content`, `git_status`, `git_diff`, `git_log`, `git_branch`
- `src/tools/` package: `BaseTool`, `ToolResult`, `ToolRegistry`
- Path safety: absolute paths and `..` traversal rejected with `POLICY_BLOCK`

### Governance
- `GovernanceGate`: RBAC (3 roles: user/developer/admin), rate limiting (10 calls/min), injection scan
- `AuditLogger`: in-memory buffer + JSONL persistence (`logs/audit.jsonl`)
- Configurable via `backend/config.py`: `tool_enabled`, `governance_rbac`, `governance_rate_limit`

### Chat — Tool Calling Loop
- LLM returns `tool_calls` → governance gate checks → execute tool → audit log
- Tool results fed back to LLM for follow-up text generation
- SSE events: `tool_call`, `tool_result`, `tool_blocked`

### Frontend — Tool Call Status Cards
- Inline tool call cards with green/red/orange status indicators
- Per-tool icons (File, Folder, Search, Git)
- Streaming SSE event handling for tool events

### Adapters
- DeepSeek and OpenAI adapters parse `tool_calls` from API responses
- Tools accepted in both `ToolDefinition` and raw dict formats

## v0.1.0 (2026-07-05)

Initial MVP release — Chat + Stats.

### Chat
- Multi-provider SSE streaming (DeepSeek, OpenAI, Gemini)
- Multi-turn conversation with history
- Markdown rendering (code blocks, tables, lists)
- Model and provider selection

### Stats
- Total calls, tokens, cost, duration overview
- By-agent and by-model breakdown (pie charts)
- Hourly/daily trend bar charts
- Daily budget monitor
- Session report table
- Filter by agent, model, date range
- Call quality rating

### Backend
- FastAPI + Uvicorn + SSE-Starlette
- LLM adapter factory (DeepSeek, OpenAI, Gemini)
- StatsTracker with JSONL persistence
- Cost estimation per model
- Loguru logging (console + file rotation)

### Frontend
- Next.js 14 + TypeScript + Tailwind CSS
- Chat page with real-time streaming
- Stats dashboard with Recharts (bar, pie)
- Dark theme, responsive layout

### Infrastructure
- Docker Compose (backend + frontend)
- Dockerfile for backend
- `.env.example` with all configuration options
