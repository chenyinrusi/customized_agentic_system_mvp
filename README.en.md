# Customized Agentic System — MVP

A fully functional AI Agent system with intelligent Chat and LLM call statistics (Stats).

---

## Prerequisites

| Software | Minimum | Check | Download |
|----------|---------|-------|----------|
| Python | 3.10+ | `python --version` | [python.org](https://www.python.org/downloads/) |
| Node.js | 18+ | `node --version` | [nodejs.org](https://nodejs.org/) |
| npm | 9+ | `npm --version` | Bundled with Node.js |
| Git | Any | `git --version` | [git-scm.com](https://git-scm.com/) |

---

## Getting an API Key

Chat requires at least one LLM provider API key. DeepSeek is recommended (cheapest):

### DeepSeek (recommended, $0.14/M token)
1. Open [platform.deepseek.com/api_keys](https://platform.deepseek.com/api_keys)
2. Sign in → click **"Create API key"**
3. Copy the key (starts with `sk-`)

### OpenAI (alternative)
1. Open [platform.openai.com/api-keys](https://platform.openai.com/api-keys)
2. Sign in → click **"Create new secret key"**
3. Copy the key (starts with `sk-`)

### Gemini (alternative)
1. Open [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey)
2. Click **"Create API key"**
3. Copy the key

---

## Installation & Startup

### Step 1: Clone the project

```bash
git clone <your-repo-url> customized_agentic_system_mvp
cd customized_agentic_system_mvp
```

### Step 2: Configure API Key

```bash
cp .env.example .env
```

Open `.env` in your editor and replace the placeholder with your actual key:

```
DEEPSEEK_API_KEY=sk-paste-your-actual-key-here
```

For OpenAI use `OPENAI_API_KEY`, for Gemini use `GEMINI_API_KEY`.

The `.env` also includes governance settings (v0.2.0+):

```
TOOL_ENABLED=true            # Enable tool calling
GOVERNANCE_RATE_LIMIT=10     # Max tool calls per minute
TOOL_MAX_ROUNDS=5            # Max tool rounds per conversation
TOOL_WRITE_MODE=block        # off | block | approval | on
```

### Step 3: Start the backend

```bash
pip install -r requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8020
```

Expected output:

```
2026-07-05 12:00:00 | INFO     | backend.main | MVP backend starting — Chat + Stats enabled
INFO:     Uvicorn running on http://127.0.0.1:8020
```

> **Keep this terminal window open.**

### Step 4: Start the frontend

**Open a new terminal window:**

```bash
cd frontend
npm install
npm run dev
```

Expected output:

```
▲ Next.js 14.2.35
   Local: http://localhost:3000
```

### Step 5: Open browser

Navigate to **http://localhost:3000**

---

## Usage Guide

### Chat — Conversational AI

1. Select a model from the top dropdown (DeepSeek V4 Flash / GPT-4o / Gemini, etc.)
2. Type a message at the bottom and press **Enter** to send
3. Responses stream in real-time
4. Use **Shift+Enter** for a new line
5. Code blocks, tables, and lists render as Markdown
6. Click the gear icon to adjust Temperature, Max Tokens, and System Prompt
7. Conversations auto-save — refresh the page without losing history

### Chat — Tool Calling (v0.2.0+)

Ask the assistant to perform actions that trigger these read-only tools:

| Tool | Purpose | Example |
|------|---------|---------|
| `read_file` | Read file contents | "Read the README.md file" |
| `list_dir` | List directory contents | "What's in the src directory?" |
| `search_content` | Search file contents | "Find all TODO comments" |
| `git_status` | Check git workspace status | "What files have changed?" |
| `git_log` | View recent commits | "Show me recent commits" |
| `git_diff` | View uncommitted changes | "Show the changes" |
| `git_branch` | List git branches | "What branch am I on?" |

### Chat — Writable Tools (v0.4.0+)

The system also supports writable tools, protected by governance:

| Tool | Purpose | Policy |
|------|---------|--------|
| `write_file` | Write or overwrite files | Blocked for `user` role by default |
| `edit_file` | String-replace file edits | Set `TOOL_WRITE_MODE=on` to enable |

Tool call status is displayed as inline cards in the chat:

- 🟢 **Green** — Tool executed successfully
- 🔴 **Red** — Tool execution failed
- 🟠 **Orange** — Blocked by governance (RBAC, rate limit, or injection scan)
- 🔵 **Blue** — Requires approval (in `approval` mode)

### Chat — Settings (v0.4.0+)

Click the gear icon next to the model selector to open the Settings modal:

- **Temperature** — Slider from 0 (precise) to 2 (creative), default 0.7
- **Max Tokens** — Slider from 512 to 16384, default 4096
- **System Prompt** — Customize the assistant's behavior
- All settings auto-save to localStorage

### Chat — Session History (v0.3.0+)

Click the toggle button on the left edge to open the sidebar:

- **Session List** — All conversations sorted by last updated
- **New Chat** — Start a fresh conversation
- **Switch Session** — Click any session to restore it
- **Delete Session** — Hover and click the trash icon

### Stats — LLM Call Analytics

Every chat message is recorded. The Stats dashboard shows:

- **KPI Cards** — Total calls, tokens, cost, average duration
- **Daily Budget** — Progress bar (default $10/day)
- **Trend Chart** — Call frequency by hour or day
- **By Agent / Model Distribution** — Pie charts
- **Session List** — Sorted by last call, with per-session stats

Use the filter bar to narrow by Agent, Model, or date range.

---

## FAQ

### pip install fails
Ensure Python ≥ 3.10. On Windows, if you hit Visual C++ build errors, install [Microsoft C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/).

### npm install fails
Ensure Node.js ≥ 18. If the network is slow, try the npm mirror:
```bash
npm config set registry https://registry.npmmirror.com
```

### Frontend can't reach backend
Check that the backend is running. The default backend URL is `http://127.0.0.1:8020`.
Override with `NEXT_PUBLIC_API_URL` in `.env`.

### Chat not responding
The most common cause is a missing or incorrect API key. Check your `.env` file:
```
DEEPSEEK_API_KEY=sk-xxx   ← no extra spaces after =
```
Try switching providers (e.g., from DeepSeek to OpenAI).

### Stats has no data
Stats are sourced from backend LLM call records. Send a few chat messages, then refresh the Stats page.

### LLM didn't call any tools
Confirm `TOOL_ENABLED=true` in `.env`. Only DeepSeek and OpenAI adapters support tool calling currently.
Try more explicit instructions like "Read the README.md file" or "Show me git status."

### Tool call blocked (orange card)
Governance blocks tool calls with a reason:

- **RBAC_DENY** — Your role doesn't have permission for this tool
- **RATE_LIMIT** — Exceeded the per-minute limit (default 10), wait one minute
- **INJECTION_DETECTED** — Parameters contain dangerous patterns (path traversal, shell commands)

---

## Docker (optional)

If you have Docker installed:

```bash
docker-compose up --build
```

This builds and launches both backend (:8020) and frontend (:3000).

---

## Architecture

```
┌──────────────┐     REST / SSE     ┌──────────────────┐
│  Frontend    │ ◄─────────────────►│  Backend         │
│  Next.js 14  │                    │  FastAPI + Uvicorn│
│  React 18    │                    │  SSE-Starlette   │
│  Recharts    │                    └────────┬─────────┘
└──────────────┘                             │
                                     ┌────────▼─────────┐
                                     │  Agent Runtime   │
                                     │  LLM Adapters    │
                                     │  Stats Tracker   │
                                     └────────┬─────────┘
                                              │
                                     ┌────────▼─────────┐
                                     │  Governance      │
                                     │  Gate + Audit    │
                                     └────────┬─────────┘
                                              │
                                     ┌────────▼─────────┐
                                     │  Tool Registry   │
                                     │  10 tools total  │
                                     │  (7 read + 3 write)
                                     └──────────────────┘
```

---

## Links

- [Roadmap](ROADMAP.en.md)
- [Changelog](../CHANGELOG.md)
- [Security Policy](SECURITY.en.md)
- [Contributing](../CONTRIBUTING.md)
