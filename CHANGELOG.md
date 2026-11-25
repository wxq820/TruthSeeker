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


## 2026-11-25（求职冲刺 · 阶段 A1）

### 阶段 A1 · 测试基线补齐

按 `docs/EXECUTION_PLAN.md` 改造计划，为后续重构建立安全网。**生产代码零改动**，全部为新增测试与测试基建。

**新增测试（12 个文件，186 个用例）**
- `tests/test_api_tasks.py`（18）— 任务 API 端到端：创建/查询/状态进度/启动/干预/响应/删除，含内存 miss 回退数据库的重启场景
- `tests/test_api_models.py`（26）— 模型 CRUD、reorder 原子性、toggle、11 组厂商端点拼接参数化断言
- `tests/test_api_conversations.py`（20）— 对话与消息 CRUD、auto-title 成功/失败/截断三条路径
- `tests/test_api_prompts.py`（9）— 提示词 CRUD、幂等初始化、模板占位符完整性检查
- `tests/test_websocket.py`（9）— WS 连接/心跳/状态推送/断开清理 + ConnectionManager 生命周期
- `tests/test_stream_helper.py`（12）— SSE 解析、损坏行跳过、非 200、超时、流式异常降级到非流式
- `tests/test_call_model.py`（15）— 多厂商适配层请求构造与响应解析（含 Anthropic 原生 vs 中转站两套 header）
- `tests/test_model_validate.py`（11）— API Key 校验各 HTTP 状态码分支（401/403/404/429/500/超时/连接失败）
- `tests/test_vendor_models.py`（13）— 各厂商模型列表拉取、中转站多端点尝试、失败降级到已知模型
- `tests/test_checkpoints.py`（11）— **断点快照**（当前无调用方的死代码，阶段 G2 将激活，提前加保护）
- `tests/test_database_errors.py`（10）— 数据库空更新、None 内容、幂等初始化、is_pinned 迁移
- `tests/test_prompt_engine_extra.py`（13）— 文件回退路径、压缩器模板、摘要截断、DB 故障降级

**测试基建**
- `tests/conftest.py` 新增 `models_env`（隔离模型存储 + 重定向落盘文件，避免测试污染 `data/models.json`）、`client`（FastAPI TestClient）fixture
- `requirements-dev.txt` 增加 `pytest-cov`、`httpx`
- `pytest.ini` 增加 `filterwarnings`
- `.gitignore` 增加 `.coverage` / `.pytest_cache` / `.ruff_cache` / `htmlcov/`
- `.github/workflows/ci.yml` 增加覆盖率步骤与 artifact 上传

**结果**
- 用例数：22 → **208**
- 覆盖率：**88%**（backend / core / db / utils）
- `ruff check .` 零告警


## 2026-11-25（文档合并）

### docs 三文档合并为一

原 `docs/` 下三个文档职责重叠，合并为 `docs/EXECUTION_PLAN.md` 单一执行入口。

**合并来源**
- `docs/ROADMAP_AI_UPGRADE.md`（路线图 v7，340 行）— 已删除
- `docs/补足.md`（Agent 岗能力清单，95 行）— 已删除

**内容去向**
| 原内容 | 新位置 |
|---|---|
| 路线图的技术决策与里程碑顺序 | 阶段 A~H 主结构（本就源自路线图） |
| 路线图「明确不做的事」 | 新增 **10.2**（8 项主动取舍 + 理由） |
| 路线图「面试官风险清单」 | 新增 **10.3**（13 项追问 → 对应节点） |
| 路线图「简历故事线」 | 新增 **10.4** |
| 路线图「本地化部署清单」 | 新增 **10.5**（含诚实性例外说明） |
| 能力清单的七大部分考点 | **10.7 Agent 岗能力对照表**（每考点标注对应节点） |
| 能力清单引入的 8 个新节点 | A6/A7/C6/C7/D6/G1-G4（v2 时已并入） |

**同时做的**- 附录编号 9.x → 10.x
- 正文里指向已删文件的引用改为描述性引用（「Agent 岗能力清单」而非文件名）
- 文档头部加「本文件是唯一执行入口」说明，交代两文件来源与内容去向
- 文档版本 v2 → v3，页脚保留完整变更历史


