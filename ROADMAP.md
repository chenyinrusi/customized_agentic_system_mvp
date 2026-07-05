# Roadmap

> Project direction and milestones. This MVP showcases Chat + Stats; the full version includes 27 agent roles, a plan engine, code analysis, and more.

## Current State

| Metric | Value |
|--------|-------|
| Python | 3.10+ |
| Frontend | Next.js 14 + TypeScript |
| LLM Providers | DeepSeek / OpenAI / Gemini / Ollama |
| License | MIT |

## MVP (this repo)

- [x] Chat — SSE streaming, multi-model, multi-turn
- [x] Stats — dashboard, trends, budget, sessions
- [x] Tool calling — read-only: read_file, list_dir, search_content, git tools
- [x] Governance — RBAC, rate limiting, injection scan, audit logging
- [x] Writable tools — write_file, edit_file with approval flow
- [x] Chat history — localStorage persistence, session sidebar
- [x] Settings — temperature, max tokens, system prompt
- [ ] Frontend tests — Vitest coverage for Chat & Stats pages
- [ ] CI/CD — GitHub Actions: lint + test + Docker build
- [ ] Observability — trace_id, /metrics Prometheus endpoint
- [x] Docker Compose deployment

## Full Version (private)

The full system adds:

- 27 agent roles with role builder
- Plan decomposition engine (DAG execution)
- Multi-agent dispatch & debate
- Code graph analysis (tree-sitter, impact analysis)
- Governance & audit (RBAC, approval, rate limiting)
- Sandboxed script execution
- Ingestion pipeline (PDF, DOCX, OCR)
- E2E test suite (6549+ tests, 78% coverage)

## Next Steps

1. Gather feedback from MVP users
2. Decide which modules to open-source next
3. CI/CD for multi-platform Docker builds
4. Public API documentation
