# TruthSeeker 开发记录

> 本文档记录项目的开发进度、已完成功能和待办事项。
> **注意**: 每次代码修改后由 AI 自动追加记录。

---

## 2026-07-20 ~ 2026-07-23 开发迭代

### 已完成

- **已记录**: 详见下方每日明细

### 待完成

- [ ] 流式输出（模型响应逐字显示）
- [ ] 角色配置对勾逻辑
- [ ] 对话标题自动生成
- [ ] 辩论流程完整实现

---

## 每日明细

### 2026-07-23

#### 已完成

- **16:00**: 初始 CHANGELOG 创建
  - 文件: `CHANGELOG.md`
  - 改动: 创建开发记录文档

---

## 项目结构

```
TruthSeeker/
├── backend/              # FastAPI 后端
│   ├── api/routes/       # API 路由
│   └── main.py
├── frontend/              # React 前端
│   └── src/
│       ├── components/  # UI 组件
│       ├── lib/api.ts   # API 客户端
│       └── store/       # 状态管理
├── core/                 # 核心逻辑
│   └── prompt_engine.py
├── db/                   # 数据库
│   └── database.py
├── scripts/              # 工具脚本
│   └── update_changelog.py
└── CHANGELOG.md          # 开发记录
```

---

## 数据库表

### prompts 表
```sql
CREATE TABLE prompts (
    id TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    prompt_template TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

---

*最后更新: 2026-07-23*

---

## 2026-08-12


### 2026-08-12 16:59

- **变更**: Initial commit: TruthSeeker project
- **文件**: 


---

## 2026-09-11

### 架构清理：移除第一代（Streamlit 时代）遗留代码

**背景**: `core/` 下除 `prompt_engine.py` 外的模块（state_machine / model_gateway / context_compressor / breakpoint_manager）为第一代 Streamlit + pywebview 架构的遗留，backend 现役代码完全没有引用它们（已通过全仓库 import 扫描验证），且与 backend 另行实现的一套辩论逻辑已漂移。

#### 已完成

- **安全**: 停止跟踪 `.env` 和 `data/models.json`（含 API key），修正 `.gitignore` 中写错的路径 `backend/data/models.json` → `data/models.json`。⚠️ 两个 key 已存在于 git 历史和 GitHub 远端，需到 `api.aijws.com` 中转站轮换。
- **删除死代码**: `core/state_machine.py`、`core/context_compressor.py`、`core/breakpoint_manager.py`、`core/model_gateway.py`、`utils/retry_util.py`、`add_stream.py`、`config/model_pool.json`
- **修复 bug**: `core/prompt_engine.py` 的 `update_role_prompt()` 原引用不存在的 `self.prompts_path`（一调用即 AttributeError），改为直接持久化到 SQLite prompts 表
- **依赖瘦身**: `requirements.txt` 从 16 项精简为 fastapi / uvicorn / httpx / pydantic（移除 langchain、streamlit、openai、anthropic、dashscope、pywebview 等第一代依赖）
- **文档**: `README.md` 架构图与功能列表同步实际代码（移除对已删模块的宣传）

#### 现役保留

- `core/prompt_engine.py`（backend 唯一使用的 core 模块）、`utils/state_enum.py`、`db/database.py`、`config/role_prompts.json`（prompt 文件 fallback）

#### 待完成（下一步规划）

- [x] 辩论任务落库：`tasks_storage` 内存 dict → SQLite `tasks` 表，结果写入 `model_responses`
- [x] API key 真验证（当前 `/api/models/validate` 只检查 key 长度）
- [x] 对话标题自动生成
- [x] 测试 / lint / CI 基建
- [ ] CC-Switch 配置导入（`/api/models/import` 空壳）

---

## 2026-09-11（第二批）

### 功能与基建六连

1. **任务落库**（83df835）：任务创建/启动/发言/干预/终审/异常/删除各节点写入 SQLite；`get_task`/`get_responses`/`list_tasks` 内存 miss 回退数据库，重启后可查历史辩论；新增 `db.delete_task` 级联删除。
2. **API key 真验证**（5ca462f）：`/api/models/validate` 发送 `max_tokens=1` 最小请求真实验证，401/403→key 无效、404→地址或模型不存在、429→视为有效；已实测中转站错误透传。
3. **对话标题自动生成**（395bcc7）：新增 `POST /api/conversations/{id}/auto-title`，首条用户消息经第一个启用模型生成 ≤16 字标题；前端发送首条消息后异步刷新侧边栏。同 commit 修复 20 个历史 tsc 错误，`npm run build` 恢复通过。
4. **测试集**（0cfa3ee）：22 个 pytest 用例（prompt_engine 构建/持久化、db CRUD 往返、run_debate 调度与干预行为，mock 模型调用）；顺带修正 `build_debate_history` 优先使用中文角色名。
5. **lint + CI**（e2f601d）：ruff 全库归零（pyproject.toml）、前端 eslint 配置补齐 0 告警、GitHub Actions 双 job（后端 ruff+pytest / 前端 eslint+tsc build）。
6. **调试日志清理**：`tasks.py`/`stream_helper.py`/`models.py` 的 `[DEBATE]`/`[DEBUG]`/`[DEBUG-VM]` 调试输出改为分级 logger；前端删除载荷式 `console.log`，WebSocket 日志降级为 debug 级。


