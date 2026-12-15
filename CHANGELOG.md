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


## 2026-11-25（文档自查修正）

### EXECUTION_PLAN.md v3 → v4

对合并后的执行计划做了一次全面自查，逐条核对文档断言与仓库实际状态，修正 15 处问题。

**关键修正**

| # | 问题 | 修正 |
|---|---|---|
| 1 | 密钥泄漏被排在 A5（阶段 A 第 5 位），但它是唯一"拖不得"的节点 | **新增 A0 阻塞节点**，含泄漏实况查证、手动作废步骤、401 验证命令 |
| 2 | A1 分文件用例数手数函数定义，漏算 parametrize 展开（models 26→35、tasks 18→23、prompts 9→12、websocket 9→11） | 改为 `pytest --collect-only` 实测值，并写明该命令 |
| 3 | A2/A3 未定导入风格，验证命令互相矛盾 | A2 明确 `backend/` 为导入根、`pythonpath = [".", "backend"]`；A3 验证从 `grep` 改为 `test ! -d`，补双启动方式验证 |
| 4 | A6 完成标准要求"C4 实际用上 token 数据"，但 C4 在后续阶段，A6 完成时无法判定 | A6 改为"提供 `check_budget()` 接口"，"实际使用"移到 C4 完成标准 |
| 5 | C6 要求 mutating 工具触发用户确认，但现有干预机制是轮次间轮询，循环内无法阻塞 | C6 补充隐含前置：干预通道需升级为 `asyncio.Event` 异步等待 |
| 6 | D6 重排会覆盖 D4 的报告文件，导致三档对比失去基线 | D4 改名 `recall_at_5_pure_vector.json`，D6 输出 `recall_at_5_comparison.json` 含三档对比 |
| 7 | E2 声明"不依赖阶段 D"，但 few-shot 示例需要 D5 的 `paragraph_id` | 明确：规则文本可并行，few-shot 依赖 D5 |
| 8 | 10.7「工具调用准确率/参数正确率」标为"建议 H3 补"，H3 无此测量项 | 落到 C6（参数校验结果入 trace），H3 改为引用不重复计算 |
| 9 | D1 字数校验脚本允许 500-2000，完成标准写 500-1000 | 统一为 500-1000 |
| 10 | 正文与 10.2 残留 M1~M4b 旧编号 | 全部替换为阶段编号 |
| 11 | 0.3 全局覆盖率命令漏 `--cov=utils` | 补齐，与 A1 节点口径一致 |
| 12 | 1.2 工时表未计入 A0、且 A1 已完成未标注 | 更新为 8 节点 / 40 人日，标注 A0 待办、A1 已完成 |
| 13 | 阶段 A 完成标准写"22 涨到 60+"，实际已 208 | 更新为 ≥208 且覆盖率 ≥85% |
| 14 | 10.2 缺"为什么不 rewrite git 历史抹 key"的说明 | 补入条目，指向 A0 |
| 15 | **H1~H4 只有完成标准、没有验证命令**，违反文档自身 0.2 约束「每个节点都有验证命令」 | 四个节点补齐验证命令 |

**顺带做的**
- 0.3 补 Shell 说明（默认 Git Bash，附 PowerShell 等价形式）
- 1.1 节点结构图补 A0，阶段说明补"内部顺序理由"
- 1.3 里程碑表补"里程碑不是唯一出口"的提醒
- 10.1 回退策略表补 A0 key 泄漏与 D6 重排负结果两条
- 10.3 风险清单「数据安全」行的对应节点补 A0
- 10.7 能力对照表「安全合规」行补 A0
- H3 补鲁棒性回归用例要求
- 页脚 v4 变更记录逐条列出 14 项修正


## 2026-11-25（阶段 A / 节点 A0：密钥轮换）

### 密钥泄漏处置 —— 本项目唯一"安全阻塞项"

**背景**
初始提交 `76a9d19` 把两个中转站 API key（目标 `https://api.aijws.com`）明文写进了 `data/models.json`，同时跟踪了 `.env`。远端仓库 `github.com/wxq820/TruthSeeker` 公开，**git 历史里的 key 对所有人可见**。

`d52f805` 已把 `.env` 与 `data/models.json` 移出 git 跟踪 —— 但**停止跟踪 ≠ 密钥失效**，只要 key 没在中转站后台轮换就仍可被滥用。

**处置结果**
- 两个旧 key 实测调用均返回 **`HTTP 401`** → 已在中转站后台作废，**泄漏风险解除**
- 全历史扫描（`git rev-list --all` 逐提交 grep `sk-[a-f0-9]{32,}`）确认**历史上只出现过这 2 个 key**，无第三处泄漏源
- 当前工作区与 git 追踪文件中**无任何完整明文 key**

**本次改动**
| 文件 | 改动 |
|---|---|
| `docs/SECURITY.md` | **新增** — 密钥泄漏事件记录、轮换操作手册、数据流向图、诚实的对外表述、验证命令 |
| `.env.example` | 重写 — 补齐 `TAVILY_API_KEY` / `SEARCH_BACKEND` / 本地化路径等变量，标注优先级与"留空也能跑" |
| `docs/EXECUTION_PLAN.md` | A0 节点标记 ✅ 已完成，补充实际执行结果；**移除两处完整明文 key**，改用 `<OLD_KEY_FROM_GIT_HISTORY>` 占位 |

**为什么移除文档里的完整 key**
被 git 追踪的文档再抄一遍已泄漏的 key，只会造成二次扩散，并让泄漏扫描（`git ls-files | grep sk-...`）产生误报。完整旧 key 可用 `git show 76a9d19:data/models.json` 复现，**但任何人都不应该再使用它们**。

**为什么没有 rewrite git 历史**
`filter-repo` 需 force push，会毁掉 commit 叙事（`git log` 本身就是简历素材）、毁掉所有协作者副本，且 GitHub 上已 fork/clone 的副本无法收回。**唯一可靠的补救是让 key 本身失效**——这一条已做到。

**遗留项（归属节点 A5）**
模型 `api_key` 目前仍明文落盘在 `data/models.json`（该文件未被 git 追踪）。代码层的密钥治理——`backend/core/config.py` 统一配置入口、`.env` 加载机制、key 不再明文落盘——由 A5 处理。

**面试话术**
正确表述是"**发现并处置了密钥泄漏问题**"，不是"从未泄漏过密钥"。前者是加分项，后者经不起追问。

**验证**
- `pytest -q` → 208 passed
- `ruff check .` → All checks passed
- `git ls-files | xargs grep -l "sk-[a-f0-9]\{32,\}"` → 无输出
- `git check-ignore -v .env` → `.gitignore:49:.env`



---

## 2026-12-15

#### 新变更

- 阶段F/F3: 最终汇总报告 - 三项指标/基线对比/诚实口径
  - 新增: `scripts/build_final_report.py`（只从 `reports/` 已有报告读数字，缺字段报错不伪造）、`tests/test_final_report.py` 6用例
  - 新增: `reports/final_report.json` / `reports/final_report.md`：三项指标均含 mean/std；幻觉检出为能力基线 dry-run 数字、recall@5 三档对比、冲突标注率、Fleiss κ=0.2609 未达标如实记录
  - 口径: 能力基线（纯 prompt 无工具无知识库）→ 当前 dry-run 数字同源，真实模型待 key 后重跑；报告注明 `real_judge_run=false`
- 阶段F/F2: Fleiss kappa手写实现 - 15条人工对齐/离线模拟judge - 低一致率如实记录
  - 新增: `backend/eval/agreement.py`（手写 Fleiss' kappa + 经典例 0.210 校验）、`scripts/run_agreement.py`、`tests/test_agreement.py` 6用例
  - 新增: `data/eval/human_labels.json` 15条人工标签 + 模拟judge标签；`reports/judge_agreement.json` κ=0.2609（4评分者），低于 0.6 合格线，按回退策略如实记录（judge 标签为确定性离线模拟，`real_judge_run=false`）
  - 调整: `.gitignore` 放行 F2 报告；全量 `pytest -q` 483 passed，`ruff check .` 零告警
- 阶段F/F1: 异源多judge并行投票 - 中位数汇总/单judge失败降级
  - 新增: `backend/eval/multi_judge.py`、`tests/test_multi_judge.py`
- 阶段E/E3: 冲突裁决端到端验收 - 10用例/真实偏移/mock管线100%标注率
  - 新增: `data/eval/conflict_cases_v1.json` 10条冲突用例（覆盖10种冲突类型、指向10篇文档真实块偏移）
  - 新增: `scripts/run_conflict_eval.py`（每用例3次温度0.7，strict格式校验，mock/真实OpenAI双通道）
  - 新增: `reports/conflict_annotation.json` dry-run标注率100%（`real_judge_run=false`，真实数字待 key）
  - 新增: `tests/test_conflict_eval.py` 5用例；E1+E2+E3 共17例通过，ruff零告警
- 阶段E/E2: 冲突裁决提示词落地 - 3条真实偏移few-shot/旧库幂等迁移
  - 新增: `backend/rag/conflict_prompt.py`（3条来自01-api-design真实偏移的few-shot，均通过E1校验）
  - 调整: `PromptEngine` 仅给辩驳者/终审者注入冲突裁决规则；`config/role_prompts.json` 与 `init_default_prompts()` 同步
  - 新增: `tests/test_conflict_prompt.py` 5用例（含旧库迁移与用户模板保留）
- 阶段E/E1: 冲突权威级与严格标注格式 - 校验器/CLI/7用例
  - 新增: `backend/rag/conflict_protocol.py`（权威级归一化 internal>official>web，严格格式，统计口径）
  - 新增: `docs/CONFLICT_PROTOCOL.md`、`scripts/validate_conflict_annotation.py`
  - 新增: `tests/test_conflict_validator.py` 7用例
- 阶段D/D6: 混合检索+RRF+启发式重排与拒答 - 三档recall@5对比 - 零新增依赖
  - 新增: `backend/rag/cleaning.py` / `hybrid_retriever.py` / `reranker.py` / `backend/eval/comparison.py`
  - 调整: `retrieval_eval.py` 增加 `--compare`；`prompt_engine.py` 注入拒答规则；`vector_store.py` 暴露 `all_chunks()`
  - 新增: `tests/test_d6_retrieval.py` 5用例；`reports/recall_at_5_comparison.json` 三档对比（mock embedding：纯向量100%/拒答8%、混合100%/0%、混合+重排92%/0%；重排负结果如实记录，保留纯向量为默认）
  - 验证: 全量 `pytest -q` 456 passed，`ruff check .` 零告警
- 阶段D/D5: 段落级引用溯源 - 引用标记/偏移还原/WS推送/落库/前端查看器
  - 新增: `backend/rag/citation.py`（REF/UNCERTAIN/CONFLICT 标记格式化、解析与偏移校验）
  - 新增: `backend/api/routes/rag.py`（文档原文、段落偏移与检索 API，防路径穿越）
  - 新增: `frontend/src/components/chat/CitationList.tsx`（引用列表 + 原文弹层 + 未核实/冲突视觉区分）
  - 调整: 辩驳者/终审者提示词注入引用规范；model_response 推送 citations 并写入 model_responses.citations（旧库自动迁移）
  - 新增: `tests/test_rag_citation.py` 7用例；全量 `pytest -q` 451 passed，`ruff check .`、前端 lint/build 通过
- 阶段D/D4: 检索封装与 recall@5 评估 - 25 query/纯向量基线/可复现报告/诚实标注
  - 新增: `backend/eval/retrieval_eval.py`（load_pairs/evaluate/build_report + CLI；逐条命中明细、回退策略状态）
  - 新增: `data/eval/retrieval_pairs.json` 25条提问口吻 query，覆盖全部10篇内部文档
  - 新增: `reports/recall_at_5_pure_vector.json` 基线报告（mock embedding 离线基线，recall@5=100%，明确标注不代表生产检索质量；D6 三档对比勿覆盖）
  - 新增: `tests/test_retrieval_eval.py` 6用例（覆盖度/计算/可复现/报告/CLI/基线保留）
  - 调整: `.gitignore` 精确放行 D4 基线报告并排除 data/chroma-eval/
  - 验证: 全量 `pytest -q` 444 passed，`ruff check .` 通过
- 阶段D/D3: 本地 embedding 与向量库 - mock本地双实现/全链路不外网/持久化/溯源字段
  - 新增: `backend/rag/embedder.py`（MockEmbedder bigram哈希 + BgeEmbedder bge-small-zh-v1.5 512维懒加载）
  - 新增: `backend/rag/vector_store.py`（LocalVectorStore numpy+JSON 零依赖 + ChromaVectorStore 可选）
  - 新增: `backend/rag/retriever.py` + `backend/rag/__main__.py` 摄入CLI
  - 新增: `requirements-rag.txt` 可选依赖；`.gitignore` 排除 data/chroma/ 与 data/models/
  - 新增: `tests/test_rag_store.py` 14用例（全程 mock，CI 不下载模型）
  - 验证: 真实摄入 10 篇入库、检索返回含溯源字段；全量 `pytest -q` 438 passed，`ruff check .` 通过
- 阶段D/D2: 摄入管道与切块 - 空行切块/字符偏移溯源/标题层级/超长切分/增量覆盖
  - 新增: `backend/rag/chunking.py`（Chunk + chunk_text/chunk_markdown_file，偏移精确可还原）
  - 新增: `backend/rag/ingest.py`（ChunkStore 协议 + Json/InMemory 实现，按 doc_id 段落级覆盖）
  - 新增: `tests/test_rag_chunking.py` 14用例（偏移还原/标题层级/增量覆盖/超长切分/编码异常等）
  - 验证: 后端全量 `pytest -q` 424 passed，`ruff check .` 通过
- 阶段D/D1: 模拟企业文档编写 - 10篇虚构规范/反常识条款A1-A10/免责声明/质量检查脚本
  - 新增: `data/internal-docs/01-api-design.md` ~ `10-tech-debt.md`（每篇 736–990 字）
  - 新增: `docs/INTERNAL_DOCS.md`（虚构性声明 + A1–A10 冲突索引表）
  - 新增: `scripts/check_internal_docs.py`（数量/字数/免责声明/冲突标记校验，输出 OK）
  - 验证: `python scripts/check_internal_docs.py` 通过（10 篇，30 处冲突标记）
- 阶段C/C8: 前端工具调用轨迹可视化 - WebSocket 三态推送/折叠面板/多调用顺序/流式渲染顺序
  - 新增: `tests/test_tool_call_events.py` 3用例（成功三态/失败三态/并发保序）
  - 新增: `frontend/src/components/chat/ToolCallPanel.tsx`（折叠面板：工具名/参数/状态/耗时/结果预览）
  - 新增: 后端 `agent_loop` `tool_event_callback` + WebSocket `tool_call` 消息（running→success/error）
  - 新增: 前端 `ToolCallRecord`/`onToolCall()`/`upsertToolCall()`；工具记录绑定到最近 AI 消息气泡
  - 验证: 后端全量 `pytest -q` 410 passed，`ruff check .` 通过；前端 `npm run lint` / `npm run build` 通过
- 阶段C/C7: 决策轨迹记录（trace） - 四阶段全记录/耗时与token/失败原因/落库/实时推送/离线回放
  - 新增: `backend/core/trace.py`（`TraceEvent`/`TraceRecorder`/`replay_trace`）+ `docs/TRACE.md`
  - 新增: `tests/test_trace.py` 11用例（结构/耗时/token/失败状态/DB落库/回放/agent_loop集成/API端点）
  - 新增: `scripts/replay_trace.py`（从 DB 或 JSON 离线回放决策路径）
  - 新增: `agent_traces` 表；`GET /api/tasks/{id}/trace`；WebSocket `trace` 消息
  - 新增: 前端 `TraceEventData`/`onTrace()`/`taskApi.getTrace()`（C8 面板数据源）
  - 更新: `agent_loop.py` 新增 `trace_recorder` 注入点；`EXECUTION_PLAN.md` C7 标记完成
  - 验证: 后端全量 `pytest -q` 407 passed，`ruff check .` 通过；前端 `npm run lint` / `npm run build` 通过
- 阶段C/C6: 工具安全与参数治理 - 三级权限/参数白名单/循环内异步等待确认/前端弹窗/参数正确率统计
  - 新增: `backend/core/tool_security.py` + `docs/TOOL_SECURITY.md`
  - 新增: `tests/test_tool_security.py`(19) + `test_tool_permission_wait.py`(5) + `test_tool_permission_api.py`(4)
  - 新增: 前端 `ToolPermissionDialog.tsx`；`POST /api/tasks/{id}/tool-permission` 端点
  - 更新: `ToolSpec.permission`/`ToolRegistry` 安全集成；`agent_loop` 权限回调；`AppState.WAITING_TOOL_PERMISSION`
  - 验证: 后端全量 `pytest -q` 通过，`ruff check .` 通过；前端 `npm run lint` / `npm run build` 通过
- 阶段C/C5: 并发工具调用 - Semaphore限流并发分发,结果按tool_call_id保序回填
  - 新增: `tests/test_tool_concurrency.py` 5用例(3工具并发<0.6s非0.9s/并发上限2/部分失败/回填/保序)
  - 更新: `agent_loop.py` 新增 max_concurrent_tools 参数；`config.py`/`.env.example` 新增 AGENT_MAX_CONCURRENT_TOOLS
  - 验证: `pytest -q` 368 passed，`ruff check .` 通过
- 阶段C/C4: 终止条件与错误降级 - 三层终止/token预算复用A6/收敛兜底/工具重试降级/验证状态三态
  - 新增: `backend/core/errors.py` + `tests/test_agent_loop_robustness.py`(14用例覆盖测试矩阵6场景)
  - 更新: `agent_loop.py` 追加 token 预算终止(check_budget)/兜底提示/重试/截断4000字符/verification_status
  - 更新: `tasks.py` 发言带 verification_status,工具不可用标注;`.env.example`/`config.py` 新增 AGENT_TOKEN_BUDGET
  - 验证: `pytest -q` 363 passed，`ruff check .` 通过
- 阶段C/C3: Agent 循环骨架 - 模型→工具→结果→模型,run_debate默认走agent_loop可切换,工具调用落库
  - 新增: `backend/core/agent_loop.py` + `tests/test_agent_loop.py`(9用例) + `tests/test_tool_calls_db.py`(4用例)
  - 更新: `tasks.py` 新增 `_agent_speech()` 与 `USE_AGENT_LOOP` 开关；`stream_helper.py` 支持 tools 参数与流式 tool_calls 累积
  - 更新: `database.py` 新增 `tool_calls` 表与读写方法；`config.py`/`.env.example` 新增配置项
  - 验证: `pytest -q` 349 passed，`ruff check .` 通过，`test_debate_schedule.py` 6 passed
- 阶段C/C2: 搜索工具实现（可插拔） - mock/wikipedia/tavily 三后端 / 统一返回结构 / 配置切换 / 真实 Wikipedia 调用记录
  - 新增: `truthseeker_tools/tools/{search,registry}.py` + `tools/backends/{mock,wikipedia,tavily}.py`
  - 更新: MCP server 接入 `web_search` 工具；`tests/conftest.py` 加入 server 路径
  - 新增: `tests/test_search_backend.py` 11 用例；`docs/SEARCH_BACKENDS.md` 真实调用记录
  - 验证: `pytest -q tests/test_search_backend.py` 11 passed，`ruff check .` 通过
- 阶段C/C1: MCP 协议边界与工具抽象 - tool_spec 双格式转换 / tool_registry 校验与并发分发 / mcp_client 桥接 / 自研 server 骨架
  - 依赖: `requirements.txt` 锁定 `mcp==0.9.1`（兼容 pydantic 2.5.3）
  - 新增: `backend/core/{tool_spec,tool_registry,mcp_client}.py`
  - 新增: `mcp-servers/truthseeker-tools/`（独立包 + ping 工具 + README）
  - 新增: `tests/test_{tool_spec,tool_registry,mcp_client}.py`（26 个用例）
  - 验证: `pytest -q` 325 passed，`ruff check .` 通过
- 阶段B/B4: 基线报告生成模块 - 维度兼容映射/能力基线与系统基线口径区分/dry-run报告验证
