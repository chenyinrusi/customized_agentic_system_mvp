# TODO

> 项目待办列表，按优先级排序。

## 下一阶段

- [x] **对话历史持久化** — localStorage 保存对话，刷新不丢失，可查看/删除历史会话
- [x] **可写工具** — `write_file` / `edit_file`，配合 governance 审批流
- [x] **前端设置页** — 温度 / max_tokens 参数可调

## 未来规划

- [ ] **CI/CD** — GitHub Actions: lint + test + Docker build
- [ ] **后端可观测性** — 请求追踪 trace_id + Metrics 端点（/metrics Prometheus）
- [ ] **Adapters 代码去重** — 将三个 adapter 共通的 tool_calls 解析逻辑提取到 BaseLLM
- [ ] **Stats 分页** — stats API 全量加载改为流式分页，防止 JSONL 文件过大时 OOM
- [ ] **前端测试** — Jest / Vitest 覆盖 Chat / Stats 页面
- [ ] **多语言文档** — 英文版 README / ROADMAP / SECURITY

## 已知技术债务

- [x] `backend/config.py` 使用 Pydantic V2 已废弃的 `class Config` 语法 → 已迁移到 `model_config`
- [x] `src/llm/factory.py` 中 `_read_dotenv` 手动解析 .env → 已用 `load_dotenv()` 替换
- [x] 前端 SSE 解析采用逐行 `JSON.parse` → 已改为标准 EventSource 格式解析

---

> 最后更新: 2026-07-05
