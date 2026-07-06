# Customized Agentic System — MVP

> AI Agent Framework · Chat + Stats Demo

---

## Quick Navigation

- [Quick Start Guide](../README.en.md)
- [Roadmap](../ROADMAP.en.md)
- [Changelog](../CHANGELOG.en.md)
- [Security Policy](../SECURITY.en.md)

---

## What is this?

This is the **MVP showcase** of the Customized Agentic System — a modular AI agent framework.

The full system includes 27 agent roles, loop pipeline, plan decomposition, multi-agent debate,
governance, sandbox execution, and more. This MVP focuses on two capabilities:

- **Chat** — real-time conversational AI with SSE streaming, multi-model support
- **Stats** — LLM call analytics dashboard with cost tracking, trends, and budget monitoring

---

## Architecture

```
Frontend (Next.js 15)  ◄── SSE ──►  Backend (FastAPI)
    Chat + Stats                        /chat  /stats
                                        /health

Backend Runtime:
    src/llm/     LLM adapters (DeepSeek, OpenAI, Gemini)
    src/stats/   Stats tracker, JSONL persistence
    src/core/    Message protocol
```

---

## Modules (Source)

| Directory | Purpose |
|-----------|---------|
| `backend/` | FastAPI server — config, main, api/chat, api/stats |
| `src/core/` | Message/Role types |
| `src/llm/` | Base adapter, DeepSeek, OpenAI, Gemini, factory |
| `src/stats/` | StatsTracker, LLMCallRecord, cost estimation |
| `src/utils/` | Logging setup |
| `frontend/` | Next.js 15 + Tailwind — Chat + Stats pages |

---

## Requirements

- Python 3.10+
- Node.js 18+
- At least one LLM API key (DeepSeek recommended)

---

## License

MIT · Copyright (c) 2026 Chen (Jarry) Pan
