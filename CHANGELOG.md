# Changelog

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
