# Roadmap

> 项目方向与里程碑。本 MVP 展示 Chat + Stats；完整版含 27 个 Agent 角色、规划引擎、代码分析等。

## Current State

| Metric | Value |
|--------|-------|
| Python | 3.11+ |
| Frontend | Next.js 14 + TypeScript |
| LLM Providers | DeepSeek / OpenAI / Gemini / Ollama |
| License | MIT |

## MVP (this repo)

- [x] Chat — SSE streaming, multi-model, multi-turn
- [x] Stats — dashboard, trends, budget, sessions
- [x] Tool calling — read_file, list_dir, search_content, git tools
- [x] Governance — RBAC, rate limiting, injection scan, audit logging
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
