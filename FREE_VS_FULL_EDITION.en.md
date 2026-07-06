# Customized Agentic System — MVP vs. Full Edition

> **Published**: July 5, 2026
> **Author**: Chen (Jarry) Pan

---

## Overview

The repository you're looking at is the **MVP (Minimum Viable Product)** edition — a free, open-source release of the Customized Agentic System, licensed under MIT. It's designed to give developers, researchers, and AI enthusiasts a working agent system they can run locally in minutes: set up an API key, start the server, and start chatting with multi-LLM support.

But make no mistake — this is only a fraction of what the system can do. The **full edition** of Customized Agentic System is a production-grade autonomous agent platform that has been in active development across dozens of iterations, with a much richer architecture spanning 35+ Python packages, 33 specialized agents, and an elaborate multi-agent orchestration engine.

This article lays out exactly what the MVP includes, and what additional capabilities exist in the full edition.

---

## What the MVP Edition Covers

The MVP is a focused, working subset:

- **Chat** — SSE-streaming conversations with DeepSeek, OpenAI, and Gemini
- **Tool Calling** — 10 tools (7 read-only: `read_file`, `list_dir`, `search_content`, `git_status`, `git_diff`, `git_log`, `git_branch`; 3 writable: `write_file`, `edit_file`, `delete_file`)
- **Governance Layer** — RBAC (3 roles), rate limiting, injection scan, audit logging
- **Stats Dashboard** — LLM call tracking with KPIs, trends, budget monitor, session reports
- **Chat History** — localStorage-based multi-session persistence
- **Settings** — Temperature, max tokens, system prompt editing
- **Authentication** — API key middleware (optional)
- **Observability** — Prometheus metrics, trace ID middleware, loguru logging
- **Deployment** — Docker Compose (backend + frontend)
- **Tests** — Backend pytest suite + frontend Vitest suite
- **Source** — ~48 key source files across `src/`, `backend/`, `frontend/`

---

## What the Full Edition Adds

The full edition builds on the same foundation but extends it dramatically — roughly **10× the codebase** with deep architectural additions:

### 1. Multi-Agent System (33 Specialized Agents)

| Agent | Role |
|-------|------|
| **Planner** | Decomposes tasks into executable plans with checkpoints |
| **Coding Agent** | Writes, reviews, and refactors production code |
| **Researcher** | Conducts autonomous web research, formulates hypotheses |
| **Browser Agent** | Automated web interaction via Playwright |
| **Solution Architect** | Designs system architecture given constraints |
| **Discovery Architect** | Explores unfamiliar codebases and patterns |
| **Reviewer** | Code review with quality gates and rule enforcement |
| **Tester / E2E Tester** | Generates and runs test suites autonomously |
| **Debate Agent** | Multi-perspective debate for complex decisions |
| **Business Strategist** | Strategic analysis and recommendations |
| **Documentation Writer** | Auto-generates technical docs, changelogs |
| **Knowledge Agent** | Maintains organizational knowledge base |
| **Memory Agent** | Episodic and semantic memory management |
| **Observability Agent** | Health snapshots, drift detection, maintenance |
| **Governance Agent** | Policy enforcement, amendment proposals |
| **Evaluator** | Rubric-based quality assessment |
| **Updater / Maintainer** | Dependency updates, tech debt tracking |
| … and 15 more | Including coordinator, role checker, tool builder, manifest loader, etc. |

### 2. Multi-Agent Orchestration

- **Coordinator** — Routes tasks to the right agent based on capability
- **Debate Engine** — Multiple agents debate a problem, synthesizes consensus
- **Supervisor** — Oversees agent execution, handles failures
- **Venture System** — A framework for creating structured multi-agent "ventures" with templates, role definitions, and tree-based knowledge stores
- **Pipeline System** — DAG-based execution pipelines with decomposer, router, orchestrator, HITL (human-in-the-loop) stages, project folder management, and restore capability

### 3. Advanced Governance & Compliance

- **Constitution** — A formal policy document defining system-wide rules and constraints
- **Policy Integrity** — Automated cross-referencing of constitution articles against code
- **Amendment Workflow** — Propose, review, and ratify policy changes
- **Quality Gates** — Pre-merge checks enforcing coverage, style, and safety
- **Cost Manager** — Per-agent/per-session budget tracking and enforcement
- **Data Safelist** — Whitelist/blacklist for sensitive data exposure
- **Audit Database** — Structured audit trail with state transition logging

### 4. Code Graph & System Understanding

- **Code Graph Engine** — Builds a full dependency graph of any codebase
- **Impact Analysis** — Determines what breaks if a file changes
- **Context Compressor** — Summarizes relevant code context for LLM prompts
- **Tour Generator** — Auto-generates guided codebase tours for new developers
- **MCP Server** — Model Context Protocol server exposing graph queries
- **Watch Mode** — Live file watcher that updates the graph incrementally

### 5. Sandboxed Execution

- **Docker Sandbox** — Isolated execution environment for untrusted code
- **Shell Safety** — Command whitelist/blacklist with regex guards
- **SSRF Guard** — Blocks server-side request forgery attempts
- **Path Jail** — Restricts file system access to approved directories
- **Tool Governance** — Layered tool permissions (safe / moderate / dangerous)

### 6. Knowledge & Memory

- **Knowledge Base** — Structured storage with vector embeddings, tagging, search
- **Episodic Memory** — Session-level experience logs with recall
- **Semantic Dedup** — Deduplicates semantically similar knowledge entries
- **Memory Tiering** — Hot/warm/cold memory with automatic promotion
- **Ingestion Pipeline** — Batch document ingestion with chunking, embedding, indexing
- **Self-Editing** — Agent can read and edit its own source code

### 7. Planning & Execution

- **Plan Decomposer** — Breaks complex goals into sub-tasks using LLM reasoning
- **Checkpoint/Restore** — Saves execution state mid-plan, resumes after crash
- **Task DAG** — Directed acyclic graph of dependencies between tasks
- **Ratchet Mechanism** — Proven results are locked; only forward progress allowed
- **Auto-Research Loop** — Hypothesis → experiment → ratchet → next hypothesis

### 8. Full CI/CD Pipeline

The full edition ships with **9 GitHub Actions workflows**:

| Workflow | Purpose |
|----------|---------|
| `ruff.yml` | Python linting (3115 bytes of config) |
| `mypy.yml` | Static type checking |
| `coverage.yml` | Test coverage enforcement |
| `pipeline.yml` | Full integration pipeline |
| `playwright.yml` | E2E browser tests |
| `harness.yml` | Harness/simulation runs |
| `human-sim.yml` | Human-in-the-loop simulation |
| `quality-arena.yml` | Quality arena benchmarks |
| `dependency-audit.yml` | Automated dependency auditing |

### 9. Testing Infrastructure

Beyond the basic tests in the MVP, the full edition includes:

- **Harness** — Programmatic test harness with goal definitions
- **Quality Arena** — Comparative evaluation across multiple LLM backends
- **Human Simulation** — Simulates human interaction for testing agent behavior
- **E2E Attachment & UI Tests** — Playwright-based full user flow tests
- **Redundancy Audit** — Detects duplicate test coverage
- **Persona-based Test Generation** — Generates test scenarios from user personas

### 10. Frontend Enhancements

The full edition frontend expands beyond the MVP's basic Chat + Stats pages:

- **Radix UI primitives** — Dialog, Scroll Area, Select, Tabs, Tooltip
- **Flow Graphs** — Interactive dependency graphs via `@xyflow/react`
- **Syntax Highlighting** — Code blocks rendered with `rehype-highlight`
- **Planning Tab** — Visual plan decomposition and tracking
- **Dashboard** — Comprehensive system health overview
- **Settings Pane** — Fine-grained agent configuration

---

## Side-by-Side Comparison

| Dimension | MVP (Free) | Full Edition |
|-----------|-----------|--------------|
| **Python source files** | ~30 | **355+** |
| **Agent modules** | 0 (direct chat only) | **33 specialized agents** |
| **Tool count** | 10 | **50+** across fs, git, sandbox, browser, code graph, search, etc. |
| **LLM providers** | 3 (DeepSeek, OpenAI, Gemini) | Same 3 + Ollama, plus model alias/syncer |
| **Governance** | RBAC + rate limit + injection scan | Full constitution, policy integrity, amendments, cost manager, quality gates |
| **CI/CD** | 1 GitHub Actions workflow (lint + test + Docker) | **9 GitHub Actions workflows** |
| **E2E testing** | None | Playwright suite + harness + human sim |
| **Memory** | None | Episodic + semantic + tiered memory |
| **Knowledge base** | None | Vector-embedded knowledge with search |
| **Sandbox** | None | Docker sandbox + shell safety + path jail |
| **Code analysis** | None | Full code graph + impact analysis + MCP |
| **Multi-agent** | Single-thread chat | Orchestrated multi-agent with debate, coordinator, supervisor |
| **Pipeline** | None | DAG-based pipeline with HITL |
| **Frontend** | Basic Chat + Stats | Enhanced with flow graphs, planning UI, Radix components |

---

## Why Two Editions?

The MVP exists for three reasons:

1. **On-ramp for new users** — Get something running in 5 minutes without needing to understand a complex system.
2. **Community contribution** — Open-source under MIT so developers can fork, extend, and learn from a clean, minimal codebase.
3. **Proof of concept** — Demonstrate the core value proposition before committing to the full system's complexity.

The full edition is the production system used internally — it's more powerful, but it requires deeper understanding of the agent ecosystem, its configuration model, and its operational patterns.

---

## Licensing

- **MVP edition**: MIT — free for any use, including commercial.
- **Full edition**: Proprietary license — contact the author for access.

---

*Questions? Interested in the full edition? Reach out to **Chen (Jarry) Pan** at jarrypan@gmail.com.*
