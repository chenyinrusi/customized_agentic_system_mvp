# TODO

> 项目待办列表，按优先级排序。

## 下一阶段

- [x] **对话历史持久化** — localStorage 保存对话，刷新不丢失，可查看/删除历史会话
- [x] **可写工具** — `write_file` / `edit_file`，配合 governance 审批流
- [x] **前端设置页** — 温度 / max_tokens 参数可调

## 未来规划

- [ ] **CI/CD** — GitHub Actions: lint + test + Docker build
- [x] **后端可观测性** — 请求追踪 trace_id + Prometheus /metrics 端点
- [x] **Adapters 代码去重** — 将三个 adapter 共通的 tool_calls 解析逻辑提取到 BaseLLM
- [x] **Stats 流式聚合** — stats API 已改为流式读取 JSONL，使用滑动窗口避免 OOM
- [x] **前端测试** — Vitest 覆盖 storage / api 模块（20 个测试）
- [x] **多语言文档** — 英文版 README / ROADMAP / SECURITY

## 待办

- [x] **路径越界 approval** — 允许用户批准工具访问 workspace 外部的文件
      - `GovernanceGate` 注入扫描中，路径越界模式 (`..`, `../`) 改为 `requires_approval=True` ✅
      - `ToolRegistry.execute()` / 工具类添加 `allow_outside` 参数跳过路径检查 ✅
      - `chat.py` 中路径越界触发 approval 流程，`approve-tool` 端点支持批准后越界执行 ✅
      - 前端已有 approval UI，路径越界时需展示被拦截的路径 ✅

## 已知技术债务

- [x] `backend/config.py` 使用 Pydantic V2 已废弃的 `class Config` 语法 → 已迁移到 `model_config`
- [x] `src/llm/factory.py` 中 `_read_dotenv` 手动解析 .env → 已用 `load_dotenv()` 替换
- [x] 前端 SSE 解析采用逐行 `JSON.parse` → 已改为标准 EventSource 格式解析

---

> 最后更新: 2026-07-06