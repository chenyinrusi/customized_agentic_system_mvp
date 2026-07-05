# Customized Agentic System — MVP

> 可实际运行的 AI Agent 系统，含智能对话（Chat）与 LLM 调用统计（Stats）。

---

## Quick Start

```bash
# 1. 配置 API Key
cp .env.example .env
# 编辑 .env，设置 DEEPSEEK_API_KEY（或 OPENAI_API_KEY）

# 2. 启动后端（Python 3.11+）
pip install -r requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8020

# 3. 新终端 — 启动前端（Node.js 18+）
cd frontend
npm install
npm run dev
```

打开 **http://localhost:3000**。

---

## 功能

### Chat
- 多模型切换（DeepSeek / OpenAI / Gemini）
- SSE 流式输出
- 多轮对话历史
- Markdown 渲染

### Stats
- 调用次数、Token、耗时、成本总览
- 按 Agent / 模型 / 会话筛选
- 趋势图（hour / day）
- 预算监控

---

## 架构

```
┌──────────────┐     REST/SSE     ┌──────────────────┐
│  Frontend    │ ◄──────────────► │  Backend         │
│  Next.js 14  │                  │  FastAPI + Uvicorn│
│  + Tailwind  │                  │  + SSE-Starlette │
└──────────────┘                  └────────┬─────────┘
                                           │
                                  ┌────────▼─────────┐
                                  │  Agent Runtime   │
                                  │  LLM Adapters    │
                                  │  Stats Tracker   │
                                  └──────────────────┘
```

---

| 指标 | 值 |
|------|-----|
| Python | 3.11+ |
| 前端 | Next.js 14 + TypeScript |
| LLM | DeepSeek / OpenAI / Gemini / Ollama |
| License | MIT |

---

[完整版路线图](ROADMAP.md) · [变更日志](CHANGELOG.md) · [安全策略](SECURITY.md) · [文档站](docs/_index.md)
