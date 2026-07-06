# MVP Phase 2: Governance + Tool Calling Design Document

> Goal: Add a governance layer and a restricted tool-calling system on top of the Chat + Stats MVP, demonstrating security architecture capabilities.
> Implementation scope: ~8 new files, ~600 lines of code.

---

## 1. Design Principles

### 1.1 Security First

- All tool invocations must pass through the governance gate
- MVP only exposes **read-only tools** (`read_file`, `list_dir`, `search`, `git status`)
- No dangerous operations such as `shell_exec`, `write_file`, `rm`
- Use governance to showcase architectural capability, not danger, to justify the architecture's necessity

### 1.2 Minimal Intrusion

- Do not alter the existing Chat SSE flow
- Insert the governance gate between the LLM adapter layer and the API layer
- Add tool routing at the Chat endpoint: detect LLM tool calls → governance review → execution → return results

### 1.3 Visible Proof

- The Stats page can display tool invocation records (who called what tool, whether it was blocked, duration)
- The Chat interface shows the tool invocation process ("Reading file xxx.md...")

---

## 2. Architecture Changes

```
                ┌──────────────────┐
     SSE ─────► │   Chat API       │
                │   /chat/stream   │
                └────────┬─────────┘
                         │
                         ▼
                ┌──────────────────┐
                │  Tool Router      │  ← New: detect LLM tool_calls
                │  (inside chat.py) │
                └────────┬─────────┘
                         │
                         ▼
                ┌──────────────────┐
                │  GovernanceGate   │  ← New: RBAC + approval + injection scan
                │  (src/governance/  │
                │   gate.py)        │
                └────────┬─────────┘
                         │
              ┌──────────┼──────────┐
              ▼          ▼          ▼
        ┌─────────┐ ┌────────┐ ┌─────────┐
        │ Allowed │ │Blocked │ │Approval │
        └────┬─────┘ └───┬────┘ └────┬────┘
             │           │           │
             ▼           │           │
        ┌─────────┐      │     ┌──────────┐
        │Execute  │      │     │Wait for  │
        │tool     │      │     │user conf.│
        └────┬────┘      │     └────┬─────┘
             │           │          │
             └───────────┼──────────┘
                         ▼
                ┌──────────────────┐
                │  Audit Log       │  ← New: every invocation recorded
                │  logs/audit.jsonl│
                └──────────────────┘
```

### Call Flow

```
1. User sends a message to Chat
2. LLM returns text chunks (normal streaming) or tool_calls (tool requests)
3. tool_calls detected → interrupt streaming, enter Tool Router
4. GovernanceGate review:
   - RBAC: does the current role have permission to call this tool?
   - Rate Limit: has the rate limit been exceeded?
   - Input Scan: do the parameters present injection risks?
   - Approval Gate: does manual confirmation need to be requested?
5. Allowed → execute tool → send result back to LLM → continue streaming
   Denied → return block reason to user
6. All operations written to audit.jsonl
```

---

## 3. New File Inventory

### 3.1 `src/governance/gate.py` — Governance Gate (~120 lines)

Core class:

```python
class GovernanceGate:
    """Tool invocation governance gate — RBAC + rate limiting + injection scan + approval"""
    
    def check(self, tool_name: str, params: dict, role: str = "user") -> GateResult:
        """Returns GateResult: .allowed / .reason / .requires_approval"""
        # 1. RBAC: does the role have permission for this tool?
        # 2. Rate Limit: has the invocation frequency been exceeded?
        # 3. Input Scan: do parameters contain dangerous patterns?
        # 4. Approval Gate: does this require manual confirmation?
```

### 3.2 `src/governance/audit.py` — Audit Log (~50 lines)

```python
class AuditLogger:
    """Records every tool invocation decision and result"""
    def log(self, event: ToolAuditEvent):
        # Write to logs/audit.jsonl
```

### 3.3 `src/governance/__init__.py`

### 3.4 `src/tools/__init__.py`

### 3.5 `src/tools/base.py` — Tool Base Class + Registry (~60 lines)

```python
class BaseTool(ABC):
    name: str
    description: str
    parameters: dict  # JSON Schema
    risk_level: str   # "safe" | "moderate" | "dangerous"
    role_required: str  # "user" | "developer" | "admin"

    @abstractmethod
    async def execute(self, **params) -> ToolResult: ...

class ToolRegistry:
    """Singleton — register and look up tools"""
    def register(self, tool: BaseTool):
    def get(self, name: str) -> BaseTool | None:
    def list_for_role(self, role: str) -> list[BaseTool]:
    def to_llm_definitions(self, role: str) -> list[dict]:  # OpenAI tool format
```

### 3.6 `src/tools/file_tools.py` — Read-Only File Tools (~100 lines)

| Tool | Risk Level | Description |
|------|-----------|-------------|
| `read_file` | safe | Read a specified file, max 50KB |
| `list_dir` | safe | List directory contents |
| `search_content` | safe | Search for text within files |

`execute()` implementations for these three tools:

```python
class ReadFileTool(BaseTool):
    name = "read_file"
    risk_level = "safe"
    role_required = "user"
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "File path relative to project root"},
            "max_lines": {"type": "integer", "default": 200},
        },
        "required": ["path"],
    }

    async def execute(self, path: str, max_lines: int = 200) -> ToolResult:
        # Path safety: reject absolute paths, .. traversal
        # Read file, truncate to max_lines
```

### 3.7 `src/tools/git_tools.py` — Read-Only Git Tools (~50 lines)

| Tool | Risk Level | Description |
|------|-----------|-------------|
| `git_status` | safe | `git status --porcelain` |
| `git_diff` | safe | `git diff --stat` |

### 3.8 `backend/api/chat.py` — Refactored (~50 lines added)

Add a tool invocation loop in `chat_stream`:

```python
@router.post("/stream")
async def chat_stream(req: ChatRequest):
    # ... existing code ...
    
    # New: tool invocation loop
    async def event_generator():
        # Load tools
        tools = registry.to_llm_definitions(role="user")
        
        # Send to LLM (with tool definitions)
        async for chunk in llm.stream_chat(messages=flat, tools=tools, ...):
            if chunk.type == "text":
                yield {"event": "text", "data": json.dumps({"content": chunk.content})}
            elif chunk.type == "tool_call":
                # Governance Gate
                result = gate.check(chunk.tool_name, chunk.params)
                if result.allowed:
                    tool_output = await registry.execute(chunk.tool_name, chunk.params)
                    audit.log(...)
                    yield {"event": "tool_call", ...}
                    yield {"event": "tool_result", ...}
                    # Send result back to LLM to continue streaming
                else:
                    yield {"event": "tool_blocked", "data": json.dumps({"reason": result.reason})}
```

### 3.9 `backend/config.py` — Additional Config

```python
class Settings(BaseSettings):
    # Existing fields...
    
    # New —
    tool_enabled: bool = True            # Enable tool calling
    governance_rbac: bool = True         # Enable RBAC
    governance_rate_limit: int = 10      # Max tool invocations per minute
    governance_require_approval: bool = False  # Require manual approval
```

---

## 4. Data Flow Illustration

```
User: "读取 README.md 的内容"

Chat API → LLM (with tool definitions)
       ← LLM: tool_call(name="read_file", params={"path": "README.md"})

Tool Router → GovernanceGate.check("read_file", {"path": "README.md"})
            → RBAC: role="user", tool.role_required="user" → OK
            → Input Scan: "README.md" no dangerous pattern → OK
            → Rate Limit: check passed
            → Approval Gate: not required
            → GateResult(allowed=True)

Tool Registry → ReadFileTool.execute(path="README.md")
              → Path safety check (reject ../)
              → Read file → ToolResult(content="...", truncated=False)

Audit Logger → log(event={
    "tool": "read_file",
    "params": {"path": "README.md"},
    "result": "allowed",
    "duration_ms": 12,
    "timestamp": "2026-07-05T..."
})

Chat API → SSE event: tool_call
        → SSE event: tool_result
        → Send result back to LLM: Message(role="tool", content=result)
        → LLM continues: "The content of README.md is..."

User sees: "Reading README.md..." → "The content of README.md is..."
```

---

## 5. Frontend Changes

### 5.1 Chat Page — Tool Status Indicator (~20 lines)

Insert tool invocation cards into the message stream:

```tsx
{msg.tool_calls && msg.tool_calls.map(tc => (
  <div className="tool-indicator" style={{color: "var(--accent)", fontSize: 12}}>
    🛠 {tc.name}({tc.params.path}) — {tc.status}
  </div>
))}
```

No new dependencies, pure CSS + conditional rendering.

### 5.2 Stats Page — Tool Call Statistics (~30 lines)

Add two new display blocks:
- Tool invocation counts by tool (pie chart)
- Block rate (proportion rejected by governance)

Read from `stats.jsonl` (existing data structure already includes the tool field).

---

## 6. Security Review Checklist

| Check Item | Mitigation |
|------------|-----------|
| Path traversal | `read_file` rejects absolute paths, `..`, symlinks |
| Injection scan | Patterns like `; rm -rf` in parameters → blocked |
| Rate limiting | Max 10 tool invocations per minute per role |
| Information leakage | Read-only operations; system files (`/etc/passwd`) not returned |
| Audit trail | Every call written to `audit.jsonl` (time, tool, parameters, result) |
| API Key abuse | Calls still possible when `<env>.AGENT_API_KEY` is empty, but tool rate limit acts as safety net |

---

## 7. Implementation Task Breakdown (~5 Sessions)

### Session A: Tool Base Class + Registry + 3 File Tools
- `src/tools/base.py` (ToolRegistry, BaseTool, ToolResult)
- `src/tools/file_tools.py` (ReadFile, ListDir, SearchContent)
- `tests/test_file_tools_mvp.py`

### Session B: Governance Gate + Audit
- `src/governance/gate.py` (GovernanceGate, GateResult)
- `src/governance/audit.py` (AuditLogger)
- `src/governance/__init__.py`
- `tests/test_governance_gate.py`

### Session C: LLM Adapter — Tool Call Support
- `src/llm/base.py` add ToolDefinition (placeholder already exists)
- `src/llm/deepseek_adapter.py` add tool_calls parsing
- Ensure stream can handle `choices[0].delta.tool_calls` chunks

### Session D: Chat API Tool Routing
- `backend/api/chat.py` add tool invocation loop
- Frontend Chat page display tool invocation cards

### Session E: Stats + Git Tools + End-to-End Tests
- `src/tools/git_tools.py`
- Add tool statistics to Stats page
- Integration tests (Chat → tool invocation → stats recording)

---

## 8. Relationship to the Full Version

This MVP governance layer is a **streamlined subset** of the full `src/governance/`:

| Capability | Full Version | MVP Phase 2 |
|------------|-------------|-------------|
| RBAC | 7 roles, fine-grained permission table | 3 roles (user/dev/admin) |
| Approval | Multi-level approval, auto-reject on timeout | On/off approval (allow/block) |
| Rate Limiting | Sliding window + token bucket | Fixed window counter |
| Injection Scan | Multi-pattern regex + AST analysis | Simple pattern matching |
| Audit | Full StateTransitionEvent protocol | Structured JSONL log |
| Tool Count | 17 | 5 (read-only) |

This perfectly showcases your design philosophy: **MVP is proof of concept, full version is production-grade implementation**.

---

*Document version: v1.0 · 2026-07-05*
