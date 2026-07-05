# Customized Agentic System — MVP

可实际运行的 AI Agent 系统，含智能对话（Chat）与 LLM 调用统计（Stats）。

---

## 环境要求

| 软件 | 最低版本 | 检查命令 | 下载 |
|------|---------|---------|------|
| Python | 3.10+ | `python --version` | [python.org](https://www.python.org/downloads/) |
| Node.js | 18+ | `node --version` | [nodejs.org](https://nodejs.org/) |
| npm | 9+ | `npm --version` | 随 Node.js 自带 |
| Git | 任意 | `git --version` | [git-scm.com](https://git-scm.com/) |

> Windows 用户装 Python 时记得勾选 **"Add Python to PATH"**。

---

## 获取 API Key

Chat 功能需要至少一个 LLM 提供商的 API key。推荐 DeepSeek（最便宜）：

### DeepSeek（推荐，$0.14/M token）
1. 打开 [platform.deepseek.com/api_keys](https://platform.deepseek.com/api_keys)
2. 注册/登录 → 点 **"Create API key"**
3. 复制 key（以 `sk-` 开头）

### OpenAI（备选）
1. 打开 [platform.openai.com/api-keys](https://platform.openai.com/api-keys)
2. 登录 → 点 **"Create new secret key"**
3. 复制 key（以 `sk-` 开头）

### Gemini（备选）
1. 打开 [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey)
2. 点 **"Create API key"**
3. 复制 key

---

## 安装与运行

### 第一步：克隆项目

```bash
git clone <你的仓库URL> customized_agentic_system_mvp
cd customized_agentic_system_mvp
```

### 第二步：配置 API Key

```bash
# 复制配置模板
cp .env.example .env
```

用记事本/VS Code 打开 `.env`，找到下面这行，把 `sk-your-deepseek-key-here` 替换成你刚才复制的 key：

```
DEEPSEEK_API_KEY=sk-你的真实key粘贴到这里
```

如果用 OpenAI 就改 `OPENAI_API_KEY`，用 Gemini 就改 `GEMINI_API_KEY`。

`.env` 中还包含治理层配置（v0.2.0+），一般保持默认即可：

```
TOOL_ENABLED=true            # 是否启用工具调用
GOVERNANCE_RATE_LIMIT=10     # 每分钟最多工具调用次数
TOOL_MAX_ROUNDS=5            # 单轮对话最多工具调用轮数
```

### 第三步：启动后端

```bash
# 安装 Python 依赖（仅首次）
pip install -r requirements.txt

# 启动后端服务
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8020
```

看到类似这样的输出就说明后端跑起来了：

```
2026-07-05 12:00:00 | INFO     | backend.main | MVP backend starting — Chat + Stats enabled
INFO:     Uvicorn running on http://127.0.0.1:8020
```

> **不要关这个终端窗口**，保持它一直运行。

### 第四步：启动前端

**打开一个新的终端窗口**，输入：

```bash
cd frontend
npm install        # 安装前端依赖（仅首次）
npm run dev        # 启动开发服务器
```

看到这样就算成功：

```
▲ Next.js 14.2.35
   Local: http://localhost:3000
```

### 第五步：打开浏览器

地址栏输入 **http://localhost:3000**

---

## 使用指南

### Chat — 智能对话

1. 顶部选择框选择模型（DeepSeek V4 Flash / GPT-4o / Gemini 等）
2. 底部输入框打字，按 **Enter** 发送
3. 回复会流式输出，实时可见
4. 支持 **Shift+Enter** 换行
5. 回复中的代码块、表格、列表会以 Markdown 格式渲染

**注意**: 第一次对话时如果 API key 配置正确，1-2 秒内应看到开始输出。如果长时间无响应，检查 `.env` 中的 key 是否正确。

### Chat — 工具调用（v0.2.0+）

Ask 发送能触发 LLM 调用以下只读工具：

| 工具 | 含义 | 示例 |
|------|------|------|
| `read_file` | 读取文件内容 | "读取 README.md 的内容" |
| `list_dir` | 列出目录文件 | "看看 src 目录下有什么" |
| `search_content` | 搜索文件内容 | "搜索所有 TODO 注释" |
| `git_status` | 查看 Git 工作区状态 | "看看改了什么文件" |
| `git_log` | 查看最近提交历史 | "最近的 commit 有哪些" |
| `git_diff` | 查看未提交的改动 | "看看这次的改动" |
| `git_branch` | 列出 Git 分支 | "当前在哪个分支" |

工具调用会在 Chat 界面显示为绿色/红色/橙色卡片：
- 🟢 **绿色** — 工具执行成功，显示行数/结果数
- 🔴 **红色** — 工具执行失败
- 🟠 **橙色** — 被治理层拦截（RBAC 权限不足/速率超限/参数注入险）

治理安全层自动处理：
- **RBAC**: 仅允许 safe 等级的工具调用
- **速率限制**: 每分钟最多 10 次（可通过 `.env` 调整）
- **注入扫描**: 拦截路径穿越、shell 命令等危险参数
- **审计日志**: 所有调用记录写入 `logs/audit.jsonl`

### Stats — LLM 调用统计

Stats 页面显示所有 LLM 调用的数据统计，每当你通过 Chat 发送一次消息，这里就会多一条记录：

- **顶部 KPI 卡片**: 总调用次数、Token 用量、总成本、平均耗时
- **每日预算**: 进度条显示当日花费（默认预算 $10/天）
- **趋势图**: 按小时或按天聚合的调用频率
- **按 Agent / 模型分布**: 饼图展示占比
- **会话列表**: 按最后调用时间排序，显示每次会话的统计数据

**筛选功能**: 在页面顶部可以选择按 Agent / 模型 / 日期范围筛选数据。

---

## 常见问题

### pip install 报错
确保 Python 版本 ≥ 3.10。Windows 上如果遇到 Visual C++ 编译错误，安装 [Microsoft C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/)。

### npm install 报错
确保 Node.js 版本 ≥ 18。如果网络慢可以试试设置淘宝镜像：
```bash
npm config set registry https://registry.npmmirror.com
```

### 前端访问不了后端
确认后端是否在运行（检查终端窗口），默认后端地址是 `http://127.0.0.1:8020`。
可以在 `.env` 中设置 `NEXT_PUBLIC_API_URL` 来修改。

### Chat 没有回复
最常见的原因是 API key 没填对。检查 `.env` 文件：
```
DEEPSEEK_API_KEY=sk-xxx   ← 确保 = 后面是你复制来的 key，没有多余空格
```
也可以切换提供商试一下（比如从 DeepSeek 换成 OpenAI）。

### Stats 没有数据
Stats 的数据来自后端记录的 LLM 调用。先发几条 Chat 消息，再刷新 Stats 页面。

### LLM 没有调用工具
确认 `.env` 中 `TOOL_ENABLED=true`。当前只有 DeepSeek 和 OpenAI 适配器支持工具调用。如果用的是 Gemini，工具调用功能尚不可用。
也可以试试更明确的指令，比如"读取 README.md 的内容"、"看看当前 git 状态"等。

### 工具调用被拦截（橙色卡片）
治理层拦截工具调用时会在 Chat 界面显示橙色卡片，并标注原因：
- **RBAC_DENY**: 当前角色没有调用该工具的权限
- **RATE_LIMIT**: 超过每分钟调用上限（默认 10 次），等一分钟再试
- **INJECTION_DETECTED**: 参数包含危险模式（路径穿越、shell 命令等）

---

## Docker 一键部署（可选）

如果装了 Docker，可以直接：

```bash
docker-compose up --build
```

会自动构建并启动后端（:8020）和前端（:3000）。

---

## 架构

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
                                    │  Governance      │  ← v0.2.0
                                    │  Gate + Audit    │
                                    └────────┬─────────┘
                                             │
                                    ┌────────▼─────────┐
                                    │  Tool Registry   │  ← v0.2.0
                                    │  7 read-only     │
                                    └──────────────────┘
```

---

## 链接

- [路线图](ROADMAP.md)
- [变更日志](CHANGELOG.md)
- [安全策略](SECURITY.md)
