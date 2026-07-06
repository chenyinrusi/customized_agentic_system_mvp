# MVP 二期：Governance + Tool Calling 设计文档

> 目标：在 Chat + Stats MVP 基础上加入治理层和受限工具调用系统，展示安全架构能力。
> 实现跨度：~8 个新文件，~600 行代码。

---

## 1. 设计原则

### 1.1 安全优先

- 所有工具调用必须经过 governance gate 检查
- MVP 只开放 **只读工具**（read_file、list_dir、search、git status）
- 不做 shell_exec、write_file、rm 等危险操作
- 用 governance 展示架构能力，而不是开放危险性证明架构的必要性

### 1.2 最小侵入

- 不改变现有 Chat SSE 流向
- 在 LLM 适配层和 API 层之间插入 governance gate
- Chat 端点增加工具路由：检测 LLM 是否调用工具 → governance 审查 → 执行 → 结果返回

### 1.3 可视证明

- Stats 页面能展示工具调用记录（谁调了什么工具、是否被阻止、耗时）
- Chat 界面展示工具调用过程（"正在读取文件 xxx.md..."）

---

## 2. 架构变化

```
                ┌──────────────────┐
     SSE ─────► │   Chat API       │
                │   /chat/stream   │
                └────────┬─────────┘
                         │
                         ▼
                ┌──────────────────┐
                │  Tool Router      │  ← 新增：检测 LLM tool_calls
                │  (chat.py 内)     │
                └────────┬─────────┘
                         │
                         ▼
                ┌──────────────────┐
                │  GovernanceGate   │  ← 新增：RBAC + 审批 + 注入扫描
                │  (src/governance/  │
                │   gate.py)        │
                └────────┬─────────┘
                         │
              ┌──────────┼──────────┐
              ▼          ▼          ▼
        ┌─────────┐ ┌────────┐ ┌─────────┐
        │ 通过     │ │ 拦截   │ │ 需审批  │
        └────┬─────┘ └───┬────┘ └────┬────┘
             │            │           │
             ▼            │           │
        ┌─────────┐       │     ┌──────────┐
        │执行工具  │       │     │等待用户确认│
        └────┬────┘       │     └────┬─────┘
             │            │          │
             └────────────┼──────────┘
                          ▼
                 ┌──────────────────┐
                 │  Audit Log       │  ← 新增：每次调用记录
                 │  logs/audit.jsonl│
                 └──────────────────┘
```

### 调用流程

```
1. 用户发消息给 Chat
2. LLM 返回 text chunks（正常流式）或 tool_calls（工具请求）
3. 检测到 tool_calls → 中断流式，进入 Tool Router
4. GovernanceGate 审查:
   - RBAC: 当前 role 是否有权限调用此工具
   - Rate Limit: 是否超过速率限制
   - Input Scan: 参数是否有注入风险
   - Approval Gate: 是否需要人工确认
5. 通过 → 执行工具 → 结果发回 LLM → 继续流式
   拒绝 → 返回 block reason 给用户
6. 所有操作写入 audit.jsonl
```

---

## 3. 新增文件清单

### 3.1 `src/governance/gate.py` — 治理门（~120 行）

核心类:

```python
class GovernanceGate:
    """工具调用治理门 — RBAC + 速率限制 + 注入扫描 + 审批"""
    
    def check(self, tool_name: str, params: dict, role: str = "user") -> GateResult:
        """返回 GateResult: .allowed / .reason / .requires_approval"""
        # 1. RBAC: role 是否有此工具的权限
        # 2. Rate Limit: 是否超过调用频率
        # 3. Input Scan: 参数是否包含危险 pattern
        # 4. Approval Gate: 是否需要人工确认
```

### 3.2 `src/governance/audit.py` — 审计日志（~50 行）

```python
class AuditLogger:
    """记录每次工具调用的决策和结果"""
    def log(self, event: ToolAuditEvent):
        # 写入 logs/audit.jsonl
```

### 3.3 `src/governance/__init__.py`

### 3.4 `src/tools/__init__.py`

### 3.5 `src/tools/base.py` — 工具基类 + 注册表（~60 行）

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
    """单例 — 注册和查找工具"""
    def register(self, tool: BaseTool):
    def get(self, name: str) -> BaseTool | None:
    def list_for_role(self, role: str) -> list[BaseTool]:
    def to_llm_definitions(self, role: str) -> list[dict]:  # OpenAI tool format
```

### 3.6 `src/tools/file_tools.py` — 只读文件工具（~100 行）

| 工具 | 风险等级 | 说明 |
|------|---------|------|
| `read_file` | safe | 读指定文件，最大 50KB |
| `list_dir` | safe | 列出目录内容 |
| `search_content` | safe | 在文件中搜索文本 |

这三个工具的 `execute()` 实现：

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
        # 路径安全：拒绝绝对路径、..穿越
        # 读取文件，截断到 max_lines
```

### 3.7 `src/tools/git_tools.py` — 只读 Git 工具（~50 行）

| 工具 | 风险等级 | 说明 |
|------|---------|------|
| `git_status` | safe | `git status --porcelain` |
| `git_diff` | safe | `git diff --stat` |

### 3.8 `backend/api/chat.py` — 改造（追加 ~50 行）

在 `chat_stream` 中增加工具调用循环：

```python
@router.post("/stream")
async def chat_stream(req: ChatRequest):
    # ... 现有代码 ...
    
    # 新：工具调用循环
    async def event_generator():
        # 加载工具
        tools = registry.to_llm_definitions(role="user")
        
        # 发给 LLM（带工具定义）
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
                    # 把结果发回 LLM 继续流式
                else:
                    yield {"event": "tool_blocked", "data": json.dumps({"reason": result.reason})}
```

### 3.9 `backend/config.py` — 追加配置

```python
class Settings(BaseSettings):
    # 现有字段...
    
    # 新增 —
    tool_enabled: bool = True            # 是否启用工具调用
    governance_rbac: bool = True         # 启用 RBAC
    governance_rate_limit: int = 10      # 每分钟最多工具调用次数
    governance_require_approval: bool = False  # 是否需要人工审批
```

---

## 4. 数据流示意

```
用户: "读取 README.md 的内容"

Chat API → LLM (带工具定义)
       ← LLM: tool_call(name="read_file", params={"path": "README.md"})

Tool Router → GovernanceGate.check("read_file", {"path": "README.md"})
            → RBAC: role="user", tool.role_required="user" → OK
            → Input Scan: "README.md" 无危险 pattern → OK
            → Rate Limit: 检查通过
            → Approval Gate: 不需要
            → GateResult(allowed=True)

Tool Registry → ReadFileTool.execute(path="README.md")
              → 路径安全检查（拒绝 ../）
              → 读文件 → ToolResult(content="...", truncated=False)

Audit Logger → log(event={
    "tool": "read_file",
    "params": {"path": "README.md"},
    "result": "allowed",
    "duration_ms": 12,
    "timestamp": "2026-07-05T..."
})

Chat API → SSE event: tool_call
        → SSE event: tool_result
        → 把结果发回 LLM: Message(role="tool", content=result)
        → LLM 继续生成: "README.md 的内容是..."

用户看到: "正在读取 README.md..." → "README.md 的内容是..."
```

---

## 5. 前端改动

### 5.1 Chat 页面 — 工具状态指示器（~20 行）

在消息流中插入工具调用卡片：

```tsx
{msg.tool_calls && msg.tool_calls.map(tc => (
  <div className="tool-indicator" style={{color: "var(--accent)", fontSize: 12}}>
    🛠 {tc.name}({tc.params.path}) — {tc.status}
  </div>
))}
```

无新增依赖，纯 CSS + 条件渲染。

### 5.2 Stats 页面 — 工具调用统计（~30 行）

新增两个展示块：
- 按工具统计调用次数（饼图）
- 拦截率（被 governance 拒绝的比例）

从 `stats.jsonl` 读取（现有数据结构已包含 tool 字段）。

---

## 6. 安全审查清单

| 检查项 | 措施 |
|--------|------|
| 路径穿越 | read_file 拒绝绝对路径、`..`、符号链接 |
| 注入扫描 | 参数中包含 `; rm -rf` 等 pattern → 拦截 |
| 速率限制 | 每个 role 每分钟最多 10 次工具调用 |
| 信息泄露 | 只读操作，不返回系统文件（/etc/passwd） |
| 审计追踪 | 每次调用写入 audit.jsonl（时间、工具、参数、结果） |
| API Key 滥用 | `<env>.AGENT_API_KEY` 为空时仍可调用，但 tool rate limit 兜底 |

---

## 7. 实现任务分解（~5 个 Session）

### Session A: 工具基类 + 注册表 + 3 个文件工具
- `src/tools/base.py`（ToolRegistry, BaseTool, ToolResult）
- `src/tools/file_tools.py`（ReadFile, ListDir, SearchContent）
- `tests/test_file_tools_mvp.py`

### Session B: Governance Gate + Audit
- `src/governance/gate.py`（GovernanceGate, GateResult）
- `src/governance/audit.py`（AuditLogger）
- `src/governance/__init__.py`
- `tests/test_governance_gate.py`

### Session C: LLM 适配器 — 工具调用支持
- `src/llm/base.py` 增加 ToolDefinition（已有占位）
- `src/llm/deepseek_adapter.py` 增加 tool_calls 解析
- 确保 stream 能处理 `choices[0].delta.tool_calls` 块

### Session D: Chat API 工具路由
- `backend/api/chat.py` 加入工具调用循环
- 前端 Chat 页面展示工具调用卡片

### Session E: Stats + Git 工具 + 端到端测试
- `src/tools/git_tools.py`
- Stats 页面增加工具统计
- 集成测试（Chat → 工具调用 → 统计记录）

---

## 8. 与完整版的关系

这个 MVP governance 层是完整版 `src/governance/` 的 **精简子集**：

| 能力 | 完整版 | MVP 二期 |
|------|--------|---------|
| RBAC | 7 个角色、细粒度权限表 | 3 个角色（user/dev/admin） |
| 审批 | 多级审批、超时自动拒绝 | 开关式批准（allow/block） |
| 速率限制 | 滑动窗口 + token bucket | 固定窗口计数器 |
| 注入扫描 | 多模式正则 + AST 分析 | 简单 pattern 匹配 |
| 审计 | 完整 StateTransitionEvent 协议 | 结构化 JSONL 日志 |
| 工具数 | 17 个 | 5 个（只读） |

这正好展示你的设计理念：**MVP 是概念验证，完整版是生产级实现**。

---

*文档版本: v1.0 · 2026-07-05*
