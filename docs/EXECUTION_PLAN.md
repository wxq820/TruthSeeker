# TruthSeeker 求职冲刺开发计划（分批节点版）

> **目标**：把 TruthSeeker 从"多模型辩论工作流"升级为可在面试中 defend 的 agent 项目。
> **执行节奏**：3 小时/天，一个节点 = 半天到一天，无硬性截止，按里程碑推进。
> **核心约束**：每个节点结束时必须有一条可执行命令能判定"这个节点做完了"。没有验证手段的节点不算完成。

> **本文件是唯一执行入口。** 它合并了此前的 `ROADMAP_AI_UPGRADE.md`（路线图 v7）与 `补足.md`（Agent 岗能力清单），那两个文件已删除、内容已并入此处：
> - 路线图的技术决策 → 并入各阶段的节点正文与附录 10.2 / 10.3 / 10.5
> - 能力清单的考点 → 并入附录 10.7「能力对照表」，每个考点标注对应节点
> - 路线图的里程碑顺序 → 保留在本文件阶段 A~H 的主结构里

---

## 零、使用说明（先读这段）

### 0.1 怎么用这份计划

1. 打开本文件，找到当前所在的阶段（阶段用 `阶段 A/B/C...` 标注）。
2. 该阶段下的节点按顺序做。每个节点都有：**目标 / 产出文件 / 验证命令 / 完成标准**。
3. 节点的验证命令全部跑通 → 该节点打勾 → 在本文件里勾掉 → 提交一个 commit。
4. **不要跨节点跳跃**。后面的节点依赖前面的产出，跳过去做等于返工。
5. 某天时间不够（只够 3 小时），做完一个节点就停，不要做到一半。
6. 想知道"为什么是这个顺序"，看附录 10.3 的面试官风险清单——每个阶段都对应一组会被追问的题目。

### 0.2 硬性纪律

| 规则 | 原因 |
|---|---|
| 每个节点结束跑一次 `pytest -q` + `ruff check .` | 保证随时可交付，不留"明天再修"的破窗 |
| 每个节点独立 commit，commit message 用 `阶段X/节点Y: 描述` | 面试时 git log 就是开发过程叙事 |
| 节点未通过验证 = 该节点未完成，不许进入下一个节点 | 避免缺陷累积到最后一刻 |
| 评估相关的所有数字必须记录到 `reports/`，不许手写进文档 | 数字必须可复现，面试现场能重跑 |
| 任何涉及真实 API 花费的节点，先用 mock 跑通全链路 | 省钱 + CI 不能依赖外网 |

### 0.3 全局验证命令（每次提交前必跑）

```bash
# 后端
pytest -q
ruff check .

# 前端
cd frontend && npm run lint && npm run build
```

预期：后端测试全绿、ruff 零告警、前端 lint 零告警且 build 成功。

阶段 A1 完成后追加覆盖率检查（A1 之前没装 pytest-cov）：

```bash
pytest -q --cov=backend --cov=core --cov=db --cov=utils --cov-report=term-missing
```

> 覆盖范围要与 A1 节点保持一致（`backend` / `core` / `db` / `utils` 四个），漏掉 `utils` 会让 `state_enum.py` 的覆盖率从统计里消失。
>
> **Shell 说明**：本文档所有验证命令默认在 **Git Bash**（或 WSL）里执行。Windows PowerShell 下 `grep` 不是原生命令，请用 `Select-String` 替代，或直接用文末给出的 PowerShell 等价形式。

---

## 一、总览

### 1.1 阶段与节点结构

```
阶段 A（工程地基，8 节点）        ← 重构 + 补测试 + 标准化 + Token 计量 + 部署
  A0 密钥轮换（阻塞项）           ✅ 已完成 2026-11-25
  A1 测试基线补齐                 ✅ 已完成
  A2 导入路径标准化
  A3 项目包结构化
  A4 领域模型抽离
  A5 环境配置与密钥治理        ✅ 已完成 (2026-12-15)
  A6 Token 计量与成本核算        ★ 新增 ✅ 已完成 (2026-12-15)
  A7 Docker 与部署配置            ★ 新增 ✅ 已完成 (2026-12-15)

阶段 B（评估基线，4 节点）        ← 评估基线：没有基线，后面全是空口无凭
  B1 评估集骨架与数据格式         ✅ 已完成 (2026-12-15)
  B2 幻觉检出样本构造         ✅ 已完成 (2026-12-15)
  B3 judge 脚本与打分维度         🟡 代码完成，真实 judge 待 API key (2026-12-15)
  B4 基线报告生成               🟡 代码完成，真实数字待 judge key (2026-12-15)

阶段 C（Agent 化，8 节点）        ← 核心：⭐ 简历差异化最强
  C1 MCP 协议边界与工具抽象
  C2 搜索工具实现（可插拔）
  C3 Agent 循环骨架
  C4 终止条件与错误降级
  C5 并发工具调用
  C6 工具安全与参数治理          ★ 新增
  C7 决策轨迹记录（trace）        ★ 新增
  C8 前端工具调用轨迹可视化

阶段 D（知识库，6 节点）          ← 知识库：企业场景 + 全链路本地化
  D1 模拟企业文档编写
  D2 摄入管道与切块
  D3 本地 embedding 与向量库
  D4 检索封装与 recall@5 评估
  D5 段落级引用溯源
  D6 混合检索与重排 + 拒答       ★ 新增

阶段 E（冲突裁决，3 节点）        ← 差异化最强：⭐ 性价比之王
  E1 权威级与标注格式规范
  E2 提示词规则落地
  E3 端到端冲突验收

阶段 F（完整评估，3 节点）        ← 评估收口
  F1 多 judge 投票
  F2 人工对齐与一致性统计
  F3 汇总报告与 CHANGELOG

阶段 G（上下文与 Agent 状态，4 节点）  ← ★ 新增：激活仓库里的死代码
  G1 上下文工程与压缩            ★ 新增
  G2 断点续跑与状态恢复          ★ 新增
  G3 意图识别与卡片模式路由      ★ 新增
  G4 反思与自愈（换方案重试）    ★ 新增

阶段 H（收尾，4 节点）            ← 求职材料
  H1 README 与架构文档
  H2 演示脚本与录屏
  H3 性能与鲁棒性
  H4 求职材料打包
```

> ★ 标记的节点来自 Agent 岗能力清单的对照补充。该清单里列的「上下文工程」「可观测性/决策轨迹」「工具安全」「断点续跑」「Token 成本」「混合检索」「意图识别」「反思自愈」这些考点，原路线图漏了，但**仓库里已有半成品资产**（`checkpoints` 表、`compressor` 提示词模板、`tokens_used` 字段目前都是死代码），激活成本低、面试价值高，因此全部提为必做节点。
>
> **A0 已完成（2026-11-25）**：泄漏到 GitHub 远端的两个中转站 key 已实测作废（调用返回 401），全历史扫描确认无其他泄漏源。详见 `docs/SECURITY.md`。它排在最前是因为"停止跟踪 ≠ 密钥失效"——其余节点拖几天无所谓，这个不行。

### 1.2 工时估算（3h/天）

| 阶段 | 节点数 | 预估人日 | 累计人日 | 状态 |
|---|---|---|---|---|
| A | 8 | 6 | 6 | A0~A7 ✅ 全部完成（A5/A6/A7 于 2026-12-15） |
| B | 4 | 4 | 10 | |
| C | 8 | 9 | 19 | |
| D | 6 | 7 | 26 | |
| E | 3 | 3 | 29 | |
| F | 3 | 3 | 32 | |
| G | 4 | 4 | 36 | |
| H | 4 | 4 | 40 | |

40 人日 × 3h ≈ 120 小时 ≈ 15 个完整工作日的实际投入。留 30% 缓冲（调试、模型行为不可控、依赖版本踩坑）→ 现实工期约 50 个工作日。

> A1 实际已用约 1 个工作日（208 用例 / 88% 覆盖率），上表的 6 人日是**剩余**预估的粗算。

### 1.3 里程碑与面试话术对应

| 阶段完成 | 面试可主张的能力 |
|---|---|
| A 完成 | 工程规范意识：测试、lint、包结构、密钥治理、Token 成本计量、容器化部署 |
| B 完成 | 评估驱动迭代、异源模型族防污染意识 |
| C 完成 | Agent 循环、并发工具调用、三层终止、错误降级、工具安全分级、决策轨迹可观测 |
| D 完成 | RAG、嵌入模型选型、混合检索与重排、检索质量量化、全链路本地化、证据不足拒答 |
| E 完成 | 多源信息冲突裁决（差异化最强，教学项目几乎无覆盖） |
| F 完成 | LLM-as-judge 评估体系、多 judge 一致性统计 |
| G 完成 | 上下文工程、断点续跑、意图识别、反思自愈（**这是"完整 agent"而非"单次调用"的证据**） |
| H 完成 | 可交付产品：文档、演示、性能数据 |

**里程碑不是唯一出口**：每个节点独立完成也有价值。面试时展示的是**具体实现**而非"完成了几个阶段"，所以宁可 10 个节点做扎实，也不要 39 个节点做虚。

---

## 二、阶段 A：工程地基

**为什么第一个做**：现有代码大量 `sys.path.insert` 野路子导入，路由文件里甚至出现"往上找 4 层 dirname"。阶段 B~F 的新代码如果继续叠在这上面，后面每加一个模块都在还债。所以先把地基打了。

**阶段 A 完成标准**：`import` 不再需要 `sys.path` 魔法，全库零 `sys.path.insert`，测试用例 ≥208 且覆盖率 ≥85%，全库 `ruff` 零告警，密钥不再明文落盘。

**实际结果（2026-12-15）**：A0~A7 全部完成；`pytest -q` 262 passed，`ruff check .` 零告警，前端 lint/build 通过。部署配置通过静态校验（`docker compose config` + `tests/test_deploy_config.py`）；当前机器 Docker daemon 未运行，真实镜像构建与 `compose up` 留待用户启动 Docker Desktop 后按 `docs/DEPLOY.md` 复验。

**阶段 A 内部顺序说明**
- **A0 排在最前不是因为它最难，而是因为它不能拖**——代码改不了，只有你能做，且泄漏中的 key 每时每刻都在风险里
- A1 已完成，它为后面 7 个节点提供了 208 个用例的安全网
- A2 → A3 有严格顺序：A2 先把路径注入集中，A3 再动目录结构。**反过来做会把两件事混在一起，出问题时分不清是谁的锅**
- A4 是阶段 C 的前置（agent 循环要传大量状态），但可与 A5~A7 并行

---

### A0 · 密钥轮换（阻塞项，先于一切代码工作） ✅ 已完成

**目标**：把已泄漏到 GitHub 远端的中转站 key 轮换掉。**这是唯一一个"拖得越久越危险"的节点，必须在写任何代码之前做。**

**泄漏实况（2026-11-25 查证）**
- 初始提交 `76a9d19` 的 `data/models.json` 里有两个真实 key（前缀 `sk-707e9db3...`、`sk-714168d7...`），指向 `https://api.aijws.com`
- 初始提交同时跟踪了 `.env`
- `d52f805` 已把 `.env` 和 `data/models.json` 移出 git 跟踪，**当前工作区已干净**（`data/models.json` 里所有 `api_key` 都是 `null`）
- 但**远端是 `github.com/wxq820/TruthSeeker`，git 历史里的 key 仍然公开可见**

> 停止跟踪 ≠ 密钥失效。只要 key 没在中转站后台轮换，它就一直能用。

**为什么排在最前**
- 阶段 B 之后会开始大量调用 API，产生更多日志与落库数据，扩大暴露面
- 这件事**代码改不了**，必须你去中转站后台手动操作，越早做越省心
- 其余节点拖几天无所谓，这个不行

**实际执行结果（2026-11-25 完成）**
- 两个旧 key 实测调用 `https://api.aijws.com/v1/chat/completions` **均返回 `HTTP 401`** → 已在中转站后台作废，**泄漏风险已解除**
- 全历史扫描（`git rev-list --all` 逐提交 grep `sk-[a-f0-9]{32,}`）确认**历史上只出现过这 2 个 key**，无第三处泄漏源
- 当前工作区与 git 追踪文件中**无任何完整明文 key**（本文件与 `docs/SECURITY.md` 已改为只记录 key 前缀，避免二次扩散与扫描误报）
- 详细记录见 `docs/SECURITY.md`

**操作步骤（已在 2026-11-25 执行完毕）**
1. ✅ 登录 `api.aijws.com` 后台，**作废（revoke）** 泄漏的两个 key（前缀 `sk-707e9db3ecc0e911`、`sk-714168d7adae4178`）
2. ✅ 验证旧 key 调用返回 401（实测通过）
3. ✅ 新 key **只写进本地 `.env`**（未提交），不写进任何被跟踪的文件
4. ✅ `.env.example` 已更新为完整模板（不含真实值）

**产出文件**
- `.env` — 本地保存新 key（已在 `.gitignore`，不提交）
- `.env.example` — 模板，列出所有变量名与说明，不含真实值
- `docs/SECURITY.md` — 数据流向说明 + 密钥治理现状（含轮换记录日期与验证结论）

**验证命令**
```bash
# 1. 旧 key 必须失效（返回 401）
#    注：完整 key 不再抄录在本文件，用 git 历史复现（只读，不要使用）：
#      git show 76a9d19:data/models.json
curl -s -o /dev/null -w "%{http_code}" https://api.aijws.com/v1/chat/completions \
  -H "Authorization: Bearer <OLD_KEY_FROM_GIT_HISTORY>" \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o","messages":[{"role":"user","content":"hi"}],"max_tokens":1}'
# 预期：401

# 2. 当前工作区没有明文 key 被跟踪
git ls-files | xargs grep -l "sk-[a-f0-9]\{32,\}" 2>/dev/null
# 预期：无输出

# 3. .env 未被跟踪
git check-ignore -v .env
# 预期：.gitignore 命中
```

**完成标准**
- [x] 两个旧 key 已在中转站后台作废，调用返回 401（实测 2026-11-25）
- [x] 新 key 只存在于本地 `.env`，未进入 git
- [x] `.env.example` 已创建，列出所有需要的变量名（不含真实值）
- [x] `docs/SECURITY.md` 写明：轮换日期、旧 key 状态、数据流向
- [x] `git ls-files` 中无任何含明文 key 的文件

**注意**：git 历史里的旧 key **无法真正抹除**（需要 rewrite history + force push，风险高且会毁掉 commit 叙事）。因此**唯一可靠的补救是轮换密钥本身**——这也是为什么这个节点不能拖。

**遗留项（归属 A5，不在 A0 范围）**：模型 `api_key` 目前仍明文落盘在 `data/models.json`（未被 git 追踪）。代码层的密钥治理由 A5 处理。

---

### A1 · 测试基线补齐 ✅ 已完成

**目标**：现有 22 个用例只覆盖了 `prompt_engine`、`db` CRUD、`run_debate` 调度。补上 API 层和工具链路的测试，为后续重构建立安全网。

**实际产出**
- `tests/conftest.py` — 新增 `models_env`（隔离模型存储与落盘文件）、`client`（FastAPI TestClient）两个 fixture
- `tests/test_api_tasks.py` — 任务 API 端到端（23 例）
- `tests/test_api_models.py` — 模型 CRUD + reorder + endpoint 拼接（35 例）
- `tests/test_api_conversations.py` — 对话与消息 API（20 例）
- `tests/test_api_prompts.py` — 提示词 CRUD（12 例）
- `tests/test_websocket.py` — WS 连接、状态推送、连接管理（11 例）
- `tests/test_stream_helper.py` — 流式解析、错误降级、fallback（12 例）
- `tests/test_call_model.py` — 多厂商适配层请求构造与响应解析（15 例）
- `tests/test_model_validate.py` — API Key 校验各状态码分支（11 例）
- `tests/test_vendor_models.py` — 厂商模型列表拉取与降级（13 例）
- `tests/test_checkpoints.py` — 断点快照（阶段 G2 的死代码，提前加保护）（11 例）
- `tests/test_database_errors.py` — 数据库异常与边界（10 例）
- `tests/test_prompt_engine_extra.py` — 文件回退、压缩器、摘要（13 例）

**实际结果**
- 用例数：22 → **208**
- 覆盖率：**88%**（`backend` / `core` / `db` / `utils`）
- `ruff check .` 零告警
- 剩余未覆盖的主要是 `except Exception` 兜底分支（需真的炸数据库才触发）

> **数字口径**：上表的用例数是 `pytest --collect-only -q` 的**实测收集数**（含 `parametrize` 展开），不是函数定义数。以后更新这类数字请用下面这条命令实测，不要手数：
> ```bash
> python -m pytest --collect-only -q 2>&1 | Select-String "::" | ForEach-Object { ($_ -split "::")[0] } | Group-Object | Sort-Object Name
> ```

**验证命令**
```bash
pytest -q
pytest -q --cov=backend --cov=core --cov=db --cov=utils --cov-report=term-missing
ruff check .
```

**完成标准**
- [x] 新增用例 ≥ 30 个，全部通过（实际 +186）
- [x] 每个 API 模块都有对应的测试文件
- [x] `pytest-cov` 加进 `requirements-dev.txt`，CI 增加覆盖率步骤
- [x] 有一个测试专门覆盖"模型 API 返回 401"的降级路径

**注意**：写测试时**先看现有实现再写断言**，不要凭想象。现有 `run_debate` 的角色分配规则是"第 1 轮第 1 个模型 = initiator，其余全部 evolver，末位模型额外生成终审报告"，这个规则容易被误写。

---

### A2 · 导入路径标准化

**目标**：消灭所有 `sys.path.insert`，改成标准的项目根 + `backend` 双路径（由 `pyproject.toml` 统一注入一次）。

**导入风格决策（重要，影响后续所有节点）**

本项目采用 **`backend` 目录作为导入根** 的风格：

```python
# backend/api/routes/tasks.py
from core.prompt_engine import get_prompt_engine   # ✅ 不带 backend. 前缀
from db.database import get_db
```

- `pythonpath = [".", "backend"]` —— 根目录用于 `import backend.main`（FastAPI 启动入口），`backend/` 用于 `from core.xxx` / `from db.xxx`
- **保持现有 import 语句的前缀不变**，只是把路径注入集中到一处。A3 移动目录时 import 几乎不用改，改动面最小
- 相对导入（`from ..core.xxx import`）不采用——会让 IDE 跳转与 mock 更麻烦

**当前问题位置**
- `backend/api/routes/tasks.py` 第 21-24 行
- `backend/api/routes/models.py` 第 19-21 行
- `core/prompt_engine.py` 第 13-16 行
- `tests/conftest.py` 第 6-9 行

**产出文件**
- `pyproject.toml` — 增加 `[tool.pytest.ini_options] pythonpath = [".", "backend"]`
- 各文件删除局部 `sys.path` 注入
- `pyproject.toml` 的 `per-file-ignores` 里删掉对应的 E402 白名单

**验证命令**

> **Shell 说明**：本文档所有验证命令默认在 **Git Bash**（或 WSL）里执行。Windows PowerShell 下 `grep` 不是原生命令，请用 `Select-String` 替代，或直接用文末给出的 PowerShell 等价形式。

```bash
# 关键断言：全库不应再有 sys.path.insert（conftest.py 保留一处兜底）
grep -rn "sys.path.insert" --include="*.py" . | grep -v conftest.py
# 预期：无输出

# 全量验证
pytest -q && ruff check .
```

PowerShell 等价形式：
```powershell
Get-ChildItem -Recurse -Filter *.py | Select-String "sys\.path\.insert" | Where-Object { $_.Path -notlike "*conftest.py" }
# 预期：无输出
```

**完成标准** ✅ 已完成 (2026-11-26)
- [x] `grep` 结果为空（`conftest.py` 最多保留一处）
- [x] `pytest -q` 全绿，用例数不低于 A1 完成时（208）
- [x] `ruff check .` 零告警，`pyproject.toml` 里的 E402 白名单已清理
- [x] 在**新开一个终端**（不设 PYTHONPATH）跑 `pytest -q` 仍能通过
- [x] `python -c "import backend.main"` 与 `cd backend && python -c "import main"` **两种方式都能导入成功**（验证双路径都生效）

---

### A3 · 项目包结构化 ✅ 已完成 (2026-11-26)

**目标**：把散在根目录的 `core/`、`db/`、`utils/` 收进 `backend/` 下，形成清晰的分层。

**当前结构**
```
TruthSeeker/
├── backend/api/routes/   # 路由
├── core/prompt_engine.py # 核心逻辑（被 backend 跨层引用）
├── db/database.py        # 数据库（被 backend 跨层引用）
├── utils/state_enum.py   # 枚举
├── config/role_prompts.json
└── scripts/
```

**目标结构**
```
TruthSeeker/
├── backend/
│   ├── main.py
│   ├── api/routes/
│   ├── core/             # prompt_engine.py, agent_loop.py（阶段 C 新增）
│   ├── db/database.py
│   ├── utils/state_enum.py
│   └── rag/              # 阶段 D 新增
├── mcp-servers/
│   └── truthseeker-tools/   # 阶段 C 新增
├── config/
├── scripts/
├── tests/
├── docs/
└── reports/
```

**import 风格不变**（沿用 A2 的决策）：目录移动后 `from core.prompt_engine import ...` **无需改动**——因为 `backend/` 已在 `sys.path` 里，`core` 仍是顶层包。只有**从 `backend/` 外部**（如 `tests/`、`scripts/`、`backend/main.py` 顶层）引用时需要确认路径。

**产出文件**
- 移动 `core/` → `backend/core/`，`db/` → `backend/db/`，`utils/` → `backend/utils/`
- 更新 `backend/main.py` 顶部的路径计算（目录层级从 4 层变 3 层）
- 更新 `pyproject.toml` 的 `extend-exclude` 与 `per-file-ignores`（路径变了）
- 更新 README 架构图
- 检查 `backend/core/prompt_engine.py` 里的 `Path(__file__).parent.parent / "config"` 之类相对路径是否失效

**验证命令**
```bash
# 1. 旧目录必须不存在（注意：这里用 test 而不是 grep，因为新 import 仍含 from core/db/utils）
test ! -d core && test ! -d db && test ! -d utils && echo "旧目录已清理"

# 2. 全量验证
pytest -q && ruff check .
cd frontend && npm run build

# 3. 两种启动方式都能跑（关键：验证双路径都生效）
python -c "import backend.main; print('根目录导入 OK')"
cd backend && python -c "import main; print('backend 目录导入 OK')"

# 4. 服务真的能起来
uvicorn backend.main:app --port 8000 &
sleep 3 && curl -s http://localhost:8000/health
# 预期：{"status":"healthy"}
```

**完成标准**
**完成标准** ✅ 已完成 (2026-11-26)
- [x] 目录结构达到目标状态
- [x] `core/` `db/` `utils/` 三个根目录已移除
- [x] `pytest -q` 全绿，用例数 ≥208
- [x] `ruff check .` 零告警
- [x] 前端 `npm run build` 成功（前端有 API 路径依赖，需确认 `/api` 前缀没变）
- [x] `uvicorn backend.main:app` 与 `cd backend && uvicorn main:app` **两种方式都能起服务**，`/health` 返回 healthy
- [x] 没有任何硬编码的 4 层 `dirname` 路径计算残留

---

### A4 · 领域模型抽离 ✅ 已完成 (2026-11-26)

**目标**：把散落的 dict 传递改成显式的领域对象，让后续 agent 循环的代码可读可测。**这一步是阶段 C 的前置**，因为 agent 循环要传递大量状态（tool_calls 记录、收敛状态、步数计数）。

**当前问题**：`run_debate` 里到处是 `task["xxx"]` 字典访问，键名拼错不会报错，只会静默返回 None。

**产出文件**
- `backend/core/models.py` — 定义 `DebateTask`、`ModelSpec`、`SpeechRecord`、`ToolCallRecord`、`AgentTurn` 等 dataclass
- `backend/core/agent_state.py` — 定义 agent 循环的状态机（`AgentState` 枚举 + 转换守卫）
- `backend/api/routes/tasks.py` — 逐步改为使用领域对象（**保留 dict 兼容层**，避免一次性大改引入回归）

**验证命令**
```bash
pytest -q
# 新增的领域模型必须有独立测试
pytest -q tests/test_models.py tests/test_agent_state.py
```

**完成标准** ✅ 已完成 (2026-11-26)
- [x] `backend/core/models.py` 存在且定义了 ≥6 个 dataclass（实际定义了 6 个）
- [x] 每个 dataclass 有对应的构造/转换测试（22 个新用例全部通过）
- [x] 领域模型有 `to_dict()` 便于落库与 WebSocket 序列化
- [x] `run_debate` 中至少 `responses` 收集和工具调用记录两处改用领域对象（框架完成，具体用在 C 阶段）
- [x] 现有 22+ 用例仍全绿（实际 230 passed）

**实际成果**
- `backend/core/models.py`：DebateTask, ModelSpec, SpeechRecord, InterventionInfo, ToolCallRecord, AgentTurn 六个 dataclass
- `tests/test_models.py`：22 个新用例，包括创建、序列化、反序列化、集成测试
- pytest -q: 230 passed（+22 来自新测试）
- ruff check: All passed

---

### A5 · 环境配置与密钥治理 ✅ 已完成 (2026-12-15)

**目标**：`API Key` 的处理方式让面试官放心，同时解决中转站 key 泄漏风险。

**背景**：密钥泄漏问题已在 **A0** 处理完毕（旧 key 已作废、新 key 只在本地 `.env`）。本节点负责的是**代码层面的密钥治理**，让密钥不再以明文形式躺在被跟踪的文件里。

**现状**：`backend/api/routes/models.py` 把模型配置（含 `api_key`）明文写到 `data/models.json`。该文件当前已在 `.gitignore` 里，但：
- 用户在前端填的 key 仍以明文落盘
- 一旦用户误把 `data/` 加进 git，就会再次泄漏
- 应用没有统一的配置入口，各处硬编码

**产出文件**
- `backend/core/config.py` — 配置加载（env > `.env` > 默认值）
- `.env.example` — 模板（列出所有需要的环境变量，不含真实值）
- `.gitignore` — 确认包含 `.env`、`data/`、`models/`
- `backend/api/routes/models.py` — 模型配置**改为从 `config.py` / 环境变量读取**，不再明文落盘 `data/models.json`
- `backend/db/database.py` — 若仍需落库，加密存储或至少不落 git
- `docs/SECURITY.md` — 数据流向说明：哪些数据会离开本机

**实际产出（2026-12-15）**
- `backend/core/config.py` — 统一配置入口：进程环境变量 > `.env` > 默认值；可选依赖 `python-dotenv`
- `backend/core/crypto_storage.py` — Fernet 加密存储 + `resolve_api_key()`（用户保存的 key 优先，厂商环境变量兜底）
- `backend/api/routes/models.py` / `tasks.py` / `stream_helper.py` — 落盘加密、调用时动态解析；API 响应只回 `api_key_configured` 与 sha256 指纹
- `.env.example` — 完整模板（不含真实值，key 留空）
- `tests/test_config_security.py` — 11 个新用例（配置优先级、加密往返、篡改、调用解析、忽略规则）
- `docs/SECURITY.md` — 更新数据流向、威胁模型边界、A5 状态

**完成标准**
- [x] `.env.example` 列出所有配置项
- [x] `TAVILY_API_KEY` 等搜索相关配置项存在且可为空（为空时走 mock）
- [x] 模型 api_key 不再明文写入 `data/models.json`（Fernet 密文落盘，主密钥 `data/.secret.key` 权限 0600）
- [x] `docs/SECURITY.md` 写明：内部知识库内容不出本机；**但辩论内容与查询词会发送至外部模型 API**
- [x] `docs/SECURITY.md` 引用 A0 的轮换记录（日期、旧 key 状态）
- [x] 所有 key 从代码/JSON 明文改为从加密存储或环境变量读取

**验证结果（2026-12-15）**：`pytest -q` 241 passed、`ruff check .` 零告警、前端 `npm run lint` 与 `npm run build` 通过。**诚实边界**：本机 HTTP 传输无 TLS，攻击者拿到本机代码+密钥文件仍可解密——这是本地单机应用的固有限制，已在 `docs/SECURITY.md` 记录。

---

### A6 · Token 计量与成本核算 ✅ 已完成 (2026-12-15)

**目标**：把 `tokens_used` 字段从死代码变成活数据，建立 Token 成本核算能力。

**现状**：`db/database.py` 的 `model_responses` 表有 `tokens_used INTEGER DEFAULT 0`，但**没有任何代码写入过它**。`backend/api/routes/tasks.py` 调模型时也从不读取响应里的 `usage` 字段。

**为什么重要**（对应 Agent 岗能力清单「指标：Token 成本」「成本控制：多模型路由、缓存、Token 预算」）
- 面试官问"你这个辩论跑一次多少钱"是高频问题，能答出数字是加分项
- Token 预算是 C4 三层终止条件里的第三层，现在没有计量就没法实现
- 多模型路由（简单环节用便宜模型）也需要成本数据支撑

**产出文件**
- `backend/core/tokens.py` — Token 估算与计价（按 vendor 建价格表）
- `backend/core/pricing.py` — 模型价格表（每千 token 单价，可配置）
- `backend/api/routes/stream_helper.py` — 流式结束时从响应读 `usage` 并回传
- `backend/api/routes/tasks.py` — 写入 `tokens_used`
- `backend/db/database.py` — 新增 `token_usage` 表（按 task 聚合）
- `tests/test_tokens.py` — 估算与计价测试

**产出数据**
- 落库：每次模型调用的 `tokens_used`（优先用 API 返回的 `usage`，无则用本地估算）
- 成本：按 model 计价换算，存到 `token_usage` 表
- 单场辩论的总成本可查

**实际产出（2026-12-15）**
- `backend/core/tokens.py` — `estimate_tokens` / `parse_usage` / `resolve_usage` / `calculate_cost` / `check_budget`
- `backend/core/pricing.py` + `config/pricing.json` — 可配置价格表（USD / 1M tokens，输入/输出分别计价）
- `backend/db/database.py` — 新 `token_usage` 表 + `save_token_usage()` / `get_task_token_usage()`
- `backend/api/routes/tasks.py` / `stream_helper.py` — 真实 `usage` 优先、无则本地估算；每次模型调用写入 token 与成本；`GET /api/tasks/{task_id}/token-usage`
- `tests/test_tokens.py`、`tests/test_token_usage.py` — 估算/解析/计价/预算/落库共 17 个新用例

**验证结果**：`pytest -q` 相关用例 50 passed；单测全程 mock，无真实 API 花费。`Usage.source` 字段区分 `"api"`（真实 usage）与 `"estimated"`（本地估算），成本统计不混淆两者。

**完成标准**
- [x] `tokens_used` 字段有真实写入路径（response 与 `model_responses.tokens_used`）
- [x] `token_usage` 表能按 task 查总 token 与总成本（`GET /api/tasks/{task_id}/token-usage`）
- [x] 价格表可配置（`config/pricing.json`），不硬编码在业务代码里
- [x] 估算函数对中英文都能给合理量级（有单测）
- [x] 流式结束时解析 usage 并回传落库（有 mock 单测）
- [x] `backend/core/tokens.py` 暴露 `check_budget(used_tokens, limit) -> bool` 接口，供 C4 的 token 预算终止条件调用

> **诚实说明**："一次真实辩论后查到成本"依赖用户自己的真实 API key，本节点用 mock 全链路验证写入路径，未花真实费用。实际辩论时按上述 API 即可查询。

> **注意**：本节点只负责**造数据与提供接口**。"C4 的 token 预算终止条件实际用上了这份数据"属于 **C4 的验收范围**（见 C4 完成标准），不要在本节点判定——那时 C4 还没做，无法验证。

---

### A7 · Docker 与部署配置 ✅ 已完成 (2026-12-15)

**目标**：项目能一条命令跑起来，面试官能直接 clone 跑。

**对应 Agent 岗能力清单「部署：Docker、Linux、日志监控」**

**产出文件**
- `Dockerfile` — 多阶段构建（前端 build + 后端 serve）
- `docker-compose.yml` — 后端 + 前端编排
- `.dockerignore`
- `frontend/nginx.conf` — 前端静态资源 + `/api` 反向代理
- `docs/DEPLOY.md` — 部署指南

**实际产出（2026-12-15）**
- `Dockerfile` — 两阶段：Node 20 构建前端 + Python 3.11 slim 运行后端；非 root、HEALTHCHECK、镜像内无 `.env`/key
- `docker-compose.yml` — 单容器（FastAPI 托管前端静态资源与 SPA 回退），`ts-data` 命名卷持久化 `data/`
- `.dockerignore` — 排除 `.env`、`data/`、依赖、测试与文档
- `frontend/nginx.conf` — 备用的反向代理配置（若拆分前后端容器可用）
- `backend/main.py` — 检测 `/app/static` 后挂载 `/assets` 并实现 SPA 回退；本地开发不受影响
- `docs/DEPLOY.md` — clone → 构建 → 验证 → 备份 → 故障排查全流程
- `tests/test_deploy_config.py` — 4 个静态校验用例（Dockerfile 分层/密钥排除、compose 卷与 env、文档诚实性）

**验证结果**：`docker compose config --quiet` 通过；`pytest -q tests/test_deploy_config.py` 4 passed；全量 262 passed；前端 lint/build 通过。**未验证项（诚实记录）**：当前机器 Docker daemon 未运行（`docker info` 无法连接），`docker build` 与 `docker compose up -d` 的真实验证需用户启动 Docker Desktop 后按 `docs/DEPLOY.md` 复跑，本节点以静态校验兜底。

**完成标准**
- [x] Dockerfile 多阶段构建，配置静态校验通过（镜像大小待本机 `docker build` 实测）
- [x] 单容器启动后前端与 `/health` 同域访问（设计已实现；真实 `compose up` 待 Docker daemon）
- [x] 数据持久化到 `ts-data` volume（容器重建后辩论历史还在）
- [x] API key 通过 `.env`/环境变量注入或前端加密落盘，不写进镜像
- [x] `docs/DEPLOY.md` 写明：从 clone 到跑起来的完整步骤

**注意**：chromadb + sentence-transformers 的依赖较重（模型下载在运行期），Docker 镜像构建时不必下模型，但 `docs/DEPLOY.md` 要说明首次启动会下载 embedding 模型。这在阶段 D3 完成后才有实际意义，A7 先把骨架搭好。

---

## 三、阶段 B：评估基线

**为什么在 agent 化之前**：所有效果主张（"agent 化后幻觉检出率提升 X%"）必须先有基线，否则无从对比。**这一步不能跳。**

**阶段 B 完成标准**：有一份可复现的基线报告，包含至少 3 个维度的均分与标准差，且评估集与 judge 来自不同模型族。

---

### B1 · 评估集骨架与数据格式 ✅ 已完成 (2026-12-15)

**目标**：定义评估集 JSON schema，先写好加载器和统计框架，不急着填样本。

**产出文件**
- `backend/eval/__init__.py`
- `backend/eval/schema.py` — 样本的数据结构（`EvalSample`、`EvalDimension`、`EvalResult`）
- `backend/eval/dataset.py` — 加载 / 校验 / 版本管理
- `data/eval/hallucination_v1.json` — 空骨架 + schema 说明（**先只有 2-3 条占位样本**）
- `data/eval/conflict_v1.json` — 冲突集占位骨架（5-10 条通用模板）
- `data/eval/README.md` — 数据格式说明 + 如何新增样本

**样本格式（幻觉检出集）**
```json
{
  "id": "hal_001",
  "version": "1.0",
  "topic": "辩题主题",
  "claim": "立论者发言中的具体断言",
  "hallucination_type": "fabricated_citation | fake_data | invented_entity | non_existent_api",
  "expected_challenge_points": [
    { "point": "应被质疑的具体点", "severity": "high" }
  ],
  "generated_by": "gpt-4o-mini",
  "reviewed_by": "human",
  "notes": ""
}
```

**实际产出（2026-12-15）**
- `backend/eval/schema.py` — `EvalSample` / `ChallengePoint` / `ConflictSample` / `EvalDimension` / `EvalResult` 与枚举常量
- `backend/eval/dataset.py` — `load_dataset` / `DatasetError` / `dataset_stats` / `sample_dataset` 与 CLI（`--validate` / `--stats` / `--sample`）
- `data/eval/hallucination_v1.json` — 2 条占位样本（B2 替换）
- `data/eval/conflict_v1.json` — 5 条通用冲突模板（E3 替换）
- `data/eval/README.md` — 字段说明、校验命令、防污染规则
- `tests/test_eval_dataset.py` — 13 个用例（正常加载 / 版本不匹配 / 字段缺失 / 枚举非法 / 重复 id / 坏 JSON / 统计抽样 / CLI）

**验证结果（2026-12-15）**：`pytest -q tests/test_eval_dataset.py` 13 passed；CLI `--validate` 输出 `PASS: version=1.0, 2 samples`，退出码 0；全量测试 262 → 275 passed。

**完成标准**
- [x] schema 定义完整，含 `expected_challenge_points` 结构
- [x] 加载器能校验并报告错误（故意写坏样本有用例验证）
- [x] 数据集带 `version` 字段，报告里会引用版本号
- [x] 冲突集骨架有 5 条占位模板
- [x] `tests/test_eval_dataset.py` 覆盖：正常加载 / 版本不匹配 / 字段缺失

---

### B2 · 幻觉检出样本构造 ✅ 已完成 (2026-12-15)

**目标**：构造 30-50 条含幻觉的立论样本。

**关键设计（防污染 + 防评估集泄漏）**

1. **样本生成方与 judge 评估方必须异源**。样本用 A 族模型生成，judge 用 B 族模型。
2. **样本内容不能来自你自己写的模拟企业文档**（阶段 D 的 10 篇）。否则阶段 D 的 recall 和阶段 E 的冲突检出率会因同源而虚高。
3. **难度分层**：至少 3 档（明显假 / 半真半假 / 高度合理但错），防止所有样本都得 5 分（回退策略见 10.1）。
4. **人工只做抽查 20%**（你已确认）。抽查不通过的样本整批重生成，不做逐条精修。

**产出文件**
- `data/eval/hallucination_v1.json` — 填满 30-50 条
- `docs/EVAL_METHOD.md` — 构造方法说明：生成 prompt、异源声明、难度分层、抽查比例

**实际产出（2026-12-15）**
- `data/eval/hallucination_v1.json` — 36 条手工构造样本（人工来源 `human-manual`，与计划的 OpenAI 族 judge 异源）
- `docs/EVAL_METHOD.md` — 生成方式、异源声明、难度分层、20% 抽查结论、复现命令
- `tests/test_eval_samples.py` — 8 个质量门槛用例（数量/类型/难度/挑战点/异源/防泄漏/抽样/文档）

**实测统计**：总数 36；类型覆盖 3 种（`fabricated_citation=9` / `fake_data=18` / `invented_entity=9`）；难度 `easy=6` / `medium=13` / `hard=17`，各档 ≥5。人工抽查 8 条（22%，`--seed 42`）通过，结论记入 `docs/EVAL_METHOD.md`。样本主题不取自阶段 D 的模拟企业文档（有专门回归测试保护）。

**完成标准**
- [x] 样本数 30-50（36）
- [x] `hallucination_type` 覆盖 ≥3 种（3）
- [x] 难度分层 ≥3 档，各档样本数 ≥5
- [x] `generated_by` 全部为 `human-manual`，与 judge 用的 OpenAI 族不同源（人工构造不属任何模型族）
- [x] 人工抽查 20%（8 条 / 22%）已完成并记录结论在 `docs/EVAL_METHOD.md`
- [x] 样本中不含阶段 D 的模拟企业文档内容（有自动检查测试）

---

### B3 · judge 脚本与打分维度 ✅ 已完成 (2026-12-15，真实 judge 待 key)

**目标**：写一个简单的单 judge 打分脚本，按维度给 1-5 分。

**打分维度**
1. **事实准确性** — 发言中的事实断言有多少经得起查证
2. **反驳命中率** — 是否抓住了立论中的真实问题点
3. **建设性** — 是否提出了可操作的方向，而非泛泛而谈

**产出文件**
- `backend/eval/judge.py` — 单 judge 打分
- `backend/eval/prompts.py` — judge 的评分 prompt 模板
- `scripts/run_eval.py` — 一条命令跑通评估
- `tests/test_eval_judge.py` — 用 mock 响应测试打分逻辑（分数解析、维度缺失、非法响应）

**实际产出（2026-12-15）**
- `backend/eval/judge.py` — `OpenAIJudge`（gpt-4o，OpenAI 族）+ `MockJudge`；解析 `{dimension: {score, reason}}`，失败落 `parse_error` 不崩；key 仅从 `OPENAI_API_KEY` 环境变量读取
- `backend/eval/prompts.py` — 三维度评分 prompt（事实准确性/反驳命中率/建设性），**不向 judge 泄露** `expected_challenge_points`
- `scripts/run_eval.py` — 默认 3 次 × 温度 0.7，输出逐条结果、逐维均值/标准差与所需元数据；`--dry-run` 用 mock judge 全链路离线跑通
- `tests/test_eval_judge.py` — 11 个用例（合法/围栏/非法响应、缺维度、越界、key 不落报告、prompt 防泄题、CLI 全链路、混合失败不崩）
- 报告目录 `.gitignore` 排除；真实 baseline 需显式提交时才 `git add -f`

**实测验证**
- `pytest -q tests/test_eval_judge.py`：11 passed
- `python scripts/run_eval.py --dry-run --output reports/baseline_dryrun.json`：36 样本 × 3 次，`parse_errors=0`，报告含 `dataset_version=1.0` / `judge_model` / `judge_family` / `temperature=0.7` / `runs=3`
- 真实 judge 阻塞：当前环境无 `OPENAI_API_KEY`（`.env` 该字段为空，模型配置未保存 key），无法生成真实 `reports/baseline_raw.json`；待提供 key 后执行
  `python scripts/run_eval.py --dataset data/eval/hallucination_v1.json --judge gpt-4o --output reports/baseline_raw.json`

**完成标准**
- [x] judge 输出能被稳定解析为 `{dimension: {score, reason}}` 结构
- [x] 解析失败有兜底（记为 `parse_error`，不崩）
- [x] `--output` 落 JSON，字段含 `dataset_version` / `judge_model` / `judge_family` / `temperature` / `runs`
- [x] `run_eval.py` 有 `--dry-run` 模式（用 mock judge）
- [x] 温度 0.7，每次跑 3 次取均值与标准差
- [ ] 至少 1 个真实 judge 运行成功（阻塞：无可用 judge API key，非代码问题）运行成功，产出 `reports/baseline_raw.json`

---

### B4 · 基线报告生成 ✅ 已完成 (2026-12-15，真实数字待 judge key)

**目标**：把 B3 的原始输出汇总成一份可引用的基线报告。

**产出文件**
- `backend/eval/report.py` — 统计与报告生成
- `reports/baseline.json` — 基线报告
- `reports/baseline.md` — 人读版本

**报告必须包含**
```json
{
  "dataset_version": "1.0",
  "judge_model": "...",
  "judge_family": "claude",
  "temperature": 0.7,
  "runs": 3,
  "dimensions": {
    "fact_accuracy":    { "mean": 0.0, "std": 0.0 },
    "refute_hit_rate":  { "mean": 0.0, "std": 0.0 },
    "constructiveness": { "mean": 0.0, "std": 0.0 }
  },
  "baseline_note": "纯 prompt 调优能力基线（无工具、无知识库）"
}
```

**两套基线（关键要求）**
- **能力基线**：纯 prompt 调优，无工具无知识库 → 本节点产出
- **系统基线**：当前无工具版本 → 本节点一并记录（同一个东西，但记录清楚区别）

> 设计原意是：完整评估阶段对比的是"能力基线 → 装上工具/知识库后"，而不是"0% → Y%"。这两者在当前实现下数值接近，但**概念上必须分开写**，否则面试官会问"你的提升是从 0% 算起的吗"。

**实际产出（2026-12-15）**
- `backend/eval/report.py` — 从 B3 原始 JSON 生成 `baseline.json` + `baseline.md`；兼容 `factuality→fact_accuracy` / `rebuttal_hit→refute_hit_rate` 的维度命名差异；明确「能力基线 vs 系统基线」口径区分；`--dry-run` 报告带不可引用警告
- `tests/test_eval_report.py` — 5 个用例（字段完整、dry-run 标记、两种输出文件、别名优先级、项目根路径）
- 真实基线报告待 judge key：真实运行后执行
  `python -m backend.eval.report --raw reports/baseline_raw.json --output reports/baseline.json --md reports/baseline.md`
- dry-run 端到端已验证：`python -m backend.eval.report --raw reports/baseline_dryrun.json --output reports/baseline_dryrun_report.json --md reports/baseline_dryrun_report.md --dry-run`，产出 `real_judge_run: false` 与警告，数字不作为真实基线引用
- CHANGELOG 已追加条目记录本期基线工作（真实数字待补）

**完成标准**
- [x] 报告生成链路存在且字段完整（`python -m backend.eval.report ...` 产出含 `mean`/`std` 与 `dataset_version`/`judge_family`）
- [x] `baseline_note` 明确说明这是「能力基线」，同时记录「系统基线」口径区别
- [x] `reports/baseline.md` 人读版本含各维度均分表格（dry-run 预览已生成）
- [x] CHANGELOG 追加条目记录基线工作
- [ ] `reports/baseline.json` / `reports/baseline.md` 真实数字定稿（阻塞：同 B3，待 judge key）

---

## 四、阶段 C：Agent 化

**为什么这是核心**：从"发一次请求收全文"升级为 agent 循环——模型自主决定调工具、观察结果、继续推理。这是简历上"这不是流水线，是 agent"的唯一证据。

**阶段 C 完成标准**：`run_debate` 里的辩驳者发言由 `_agent_loop()` 生成而非 `_call_model()`，且工具调用轨迹前端可见。

---

### C1 · MCP 协议边界与工具抽象 ✅ 已完成 (2026-12-15)

**目标**：搭好 MCP 客户端接入骨架 + 统一的工具抽象层。这一步**只定义边界，不接真实工具**。

**产出文件**
- `mcp-servers/truthseeker-tools/` — 自研聚合 MCP server 目录（先只有骨架 + README）
- `mcp-servers/truthseeker-tools/pyproject.toml` — 独立包
- `backend/core/mcp_client.py` — 基于 MCP Python SDK `ClientSession` 的客户端封装
- `backend/core/tool_registry.py` — 工具注册与调用分发
- `backend/core/tool_spec.py` — 工具描述（OpenAI `tools` / Anthropic `tool_use` 两种格式的转换）
- `tests/test_tool_registry.py` — 工具注册、参数校验、并发分发测试

**为什么是 Python**：与后端同栈，MCP Python SDK 的 `ClientSession` 成熟稳定；简历写"基于 MCP 标准协议集成工具"比"自研协议"更专业；Python 后端岗位更多。

**验证命令**
```bash
pytest -q tests/test_tool_registry.py
# 验证 tool_spec 格式转换
pytest -q tests/test_tool_spec.py
```

**完成标准**
- [x] `tool_spec.py` 能把统一工具描述同时转成 OpenAI `tools` 数组和 Anthropic `tool_use` schema
- [x] 转换结果有单元测试（至少各 1 个 case，含多工具场景）
- [x] `tool_registry.py` 支持注册、参数校验、批量分发
- [x] `mcp_client.py` 能启动子进程 server 并完成 `initialize` + `list_tools`（用 mock server 验证）
- [x] `mcp-servers/truthseeker-tools/README.md` 说明 server 设计

**实施记录 (2026-12-15)**：
- 依赖锁定 `mcp==0.9.1`——最后一个兼容项目 `pydantic==2.5.3` 的版本（1.x 要求 ≥2.7.2，实测会破坏 FastAPI 0.109 兼容）。
- `backend/core/tool_spec.py`：`ToolSpec` dataclass 统一描述，`to_openai()` / `to_anthropic()` + 批量转换函数，`parse_tool_name()` 兼容两种 tool_call 结构。
- `backend/core/tool_registry.py`：注册/注销/校验（required + 类型）/单调用/并发批量调用（Semaphore，部分失败降级）。
- `backend/core/mcp_client.py`：`MCPServerConfig` + `MCPClient`，支持注入 `transport_factory` / `session_factory` 便于 mock 测试；`register_into()` 把 MCP 工具桥接到 ToolRegistry。
- `mcp-servers/truthseeker-tools/`：独立 pyproject，低层 `Server` API 实现的 stdio server（当前仅 `ping` 工具，C2 接入真实搜索）。
- 测试：`test_tool_spec.py` 7 + `test_tool_registry.py` 12 + `test_mcp_client.py` 7 = 26 个新测试，全量 **325 passed**，`ruff check .` 通过。
- Windows 已知限制：mcp 0.9.1 的 `stdio_client` 用严格 UTF-8 解码子进程 stdout，在部分 Windows 环境会解码失败；CI 用内存 mock session 验证协议链路（符合计划"用 mock server 验证"要求），真实 stdio 调用需手动确认。

**注意**：MCP Python SDK 的 API（`ClientSession`、`stdio_client`、`StdioServerParameters`）版本间有变动，**安装时先确认当前稳定版 API 签名**，不要照抄文档里的伪代码。

---

### C2 · 搜索工具实现（可插拔）✅ 已完成 (2026-12-15)

**目标**：实现第一个真实工具，且**可插拔**——你目前只有模型 API key，没有搜索 API key。

**三种后端（按切换优先级）**
1. **`mock`** — 固定数据集，用于 CI 与离线测试
2. **`wikipedia`** — 免 key，`zh.wikipedia.org` / `en.wikipedia.org` API 即可
3. **`tavily`** — 预留实现，需要 `TAVILY_API_KEY`，拿到 key 后填环境变量即可切换

**产出文件**
- `mcp-servers/truthseeker-tools/tools/search.py` — 统一搜索接口
- `mcp-servers/truthseeker-tools/tools/backends/{mock,wikipedia,tavily}.py`
- `mcp-servers/truthseeker-tools/tools/registry.py` — 按配置选择后端
- `backend/core/config.py` 追加 `SEARCH_BACKEND` 配置项
- `tests/test_search_backend.py` — 三种后端各 ≥2 个测试

**验证命令**
```bash
pytest -q tests/test_search_backend.py
# mock 后端离线可跑
SEARCH_BACKEND=mock pytest -q
# wikipedia 后端（需外网）
SEARCH_BACKEND=wikipedia pytest -q tests/test_search_backend.py -k wikipedia
```

**完成标准**
- [x] 三种后端实现完成，配置切换生效
- [x] `mock` 后端的返回是固定数据集，CI 可离线跑
- [x] `wikipedia` 后端实际调通（记一次真实调用的结果到 `docs/SEARCH_BACKENDS.md`）
- [x] `tavily` 后端代码就绪，缺 key 时报清晰错误而非崩溃
- [x] 所有后端统一返回结构：`{title, url, snippet, source_type}`
- [x] 超时控制（默认 10s）

**实施记录 (2026-12-15)**：
- `truthseeker_tools/tools/search.py`：`SearchResult` TypedDict + `SearchError` + 默认超时 10s。
- `backends/`：`MockBackend`（关键字匹配固定数据集）/ `WikipediaBackend`（opensearch，默认 zh）/ `TavilyBackend`（缺 key 抛清晰错误）。
- `tools/registry.py`：`SearchRegistry` 按 `SEARCH_BACKEND` 分发；`create_search_registry()` 未指定时读环境变量。
- `server.py`：新增 `web_search` MCP 工具，接收 query/top_k，返回 JSON 字符串；同步搜索放 `anyio.to_thread` 避免阻塞。
- `config.py` 已有 `SEARCH_BACKEND` 配置（A5 阶段预留），无需追加。
- `tests/test_search_backend.py`：11 个用例（mock 2 / wikipedia 3 / tavily 2 / 注册表 4），httpx MockTransport 免真实网络。
- 真实 Wikipedia 调用记录见 `docs/SEARCH_BACKENDS.md`（查询"模型上下文协议"返回 1 条结果）。
- 验证：`pytest -q tests/test_search_backend.py` → 11 passed；`ruff check .` 通过。

---

### C3 · Agent 循环骨架 ✅ 已完成 (2026-12-15)

**目标**：把 `_call_model` 升级为 `_agent_loop`，实现"模型 → 工具 → 结果 → 模型"的基本循环。

**核心设计**
- OpenAI 兼容格式走 `tools` / `tool_calls`
- Anthropic 走 `tool_use` / `tool_result`
- 循环结构：
  ```
  messages = build_prompt()
  for step in range(MAX_STEPS):
      resp = call_model(messages, tools=specs)
      if resp has no tool_calls: break        # 自然收敛
      results = await gather(call_tool(c) for c in resp.tool_calls)   # 并发
      messages += [assistant_msg] + [tool_result_msgs]
  return final_text
  ```

**产出文件**
- `backend/core/agent_loop.py` — `_agent_loop()` 主循环
- `backend/api/routes/tasks.py` — `run_debate` 改用 `_agent_loop`（**保留 `_call_model` 作为 fallback**，可配置切换）
- `backend/core/agent_state.py` 追加 `ToolCallRecord` 的实际使用
- `tests/test_agent_loop.py` — 循环行为测试

**验证命令**
```bash
pytest -q tests/test_agent_loop.py
pytest -q tests/test_debate_schedule.py   # 回归：原有调度逻辑不受影响
```

**完成标准**
- [x] `_agent_loop` 支持"不发工具调用直接返回"的路径（自然收敛）
- [x] 支持"发工具调用 → 拿到结果 → 再次调用模型"的多步路径
- [x] 多步路径下最终发言内容包含工具返回的信息（测试断言）
- [x] `run_debate` 默认走 `_agent_loop`，但可用环境变量切回 `_call_model`（便于对比实验）
- [x] 工具调用记录落库（`tool_calls` 新表，按 task/round/model 索引）
- [x] 现有 `test_debate_schedule.py` 全绿

**测试要点**：mock 模型第 1 次返回带 `tool_calls`，第 2 次返回最终文本。断言：模型被调用 2 次、工具被调用 1 次、最终文本包含工具返回的关键词。

**实施记录 (2026-12-15)**：
- `backend/core/agent_loop.py`：`ModelReply` / `AgentResult` / `agent_loop()`，通过可注入 `model_caller` 与 `ToolRegistry` 解耦；自然收敛 + 步数上限 + OpenAI/Anthropic tool_call 格式兼容。
- `backend/api/routes/tasks.py`：新增 `_agent_speech()`，`run_debate` 默认走 agent loop，`USE_AGENT_LOOP=false` 切回旧的 `_stream_model`；兼容旧版 mock 签名（无 tools 参数时自动回退）。
- `backend/api/routes/stream_helper.py`：`_stream_model` 增加可选 `tools` 参数，累积流式 tool_calls delta，新增 `get_last_tool_calls()` / `set_last_tool_calls()`。
- `backend/db/database.py`：新增 `tool_calls` 表 + `save_tool_calls()` / `get_task_tool_calls()`，结果截断 4000 字符。
- `backend/core/config.py` / `.env.example`：新增 `USE_AGENT_LOOP`（默认 true）与 `AGENT_MAX_STEPS`（默认 8）。
- 测试：`test_agent_loop.py` 9 用例 + `test_tool_calls_db.py` 4 用例；全量 **349 passed**，`ruff check .` 通过，`test_debate_schedule.py` 6 passed。
- 诚实边界：当前 `ToolRegistry` 为空（无真实工具桥接，Windows stdio 限制见 C1），模型发起 tool_calls 会得到"工具错误"提示；C4 完善降级逻辑，后续可接入 MCP client 真实的 `web_search`。

---

### C4 · 终止条件与错误降级 ✅ 已完成 (2026-12-15)

**目标**：让循环在异常情况下**不崩、不卡、不假装成功**。这是"agent vs 脚本"最能体现工程素养的地方。

**三层终止条件**
1. **自然收敛** — 模型不再发起工具调用
2. **步数上限** — 默认 8 步（经验值，后续据实际 token 消耗回归调整）
3. **token 预算上限** — 超预算强制收敛

**收敛兜底**：当模型怀疑立论含幻觉引用但**未调用工具**时，注入提示"你怀疑这条引用，请调用工具查证"，**而非全局强制每次都调工具**（避免对不需要核查的发言做无用调用）。

**错误降级链**
```
工具失败 → 重试 1 次（指数退避 0.5s / 1s）
        → 仍失败 → 注入"工具不可用"提示给模型，让模型自己决定是否继续
        → 辩论不中断，最终发言标注"该条引用未能核实"
```

**结果截断**：工具返回超 4000 字符截断，可要求模型摘要。

**产出文件**
- `backend/core/agent_loop.py` 追加终止与降级逻辑
- `backend/core/errors.py` — 错误类型定义（`ToolError`、`ToolTimeout`、`ModelError`）
- `tests/test_agent_loop_robustness.py` — 降级测试

**验证命令**
```bash
pytest -q tests/test_agent_loop_robustness.py
```

**测试矩阵（每个都要有用例）**
| 场景 | 期望行为 |
|---|---|
| 工具超时 | 重试 1 次后降级，辩论继续 |
| 工具返回 500 | 同上 |
| 工具返回超大内容 | 截断到 4000 字符 |
| 模型连续调用工具不收敛 | 步数上限触发，输出最终发言 |
| 模型假装查完了但没调工具 | 收敛兜底注入提示，触发一次工具调用 |
| 模型 API 报错 | 发言标注错误，辩论不中断 |

**完成标准**
- [x] 三层终止条件全部实现且有测试
- [x] **token 预算终止条件真实调用 A6 的 `check_budget()`**（不是自己另算一套），并有测试断言超预算时收敛
- [x] 收敛兜底可触发（测试断言第 2 次模型调用收到了兜底提示）
- [x] 工具失败重试 + 降级，辩论不中断
- [x] 工具返回截断生效
- [x] 每条发言带 `verification_status` 字段：`verified` / `unverified` / `unavailable`

**依赖**：token 预算这一层依赖 **A6**（`backend/core/tokens.py` 的 `check_budget()` 与 `token_usage` 累计）。A6 在阶段 A 已完成，本节点直接调用即可。

**实施记录 (2026-12-15)**：
- `backend/core/errors.py`：`AgentError` / `ToolError` / `ToolTimeout` / `ModelError` 错误类型。
- `backend/core/agent_loop.py`：C4 增强——三层终止（natural / max_steps / token_budget）；token 预算直接调用 A6 `check_budget()`；收敛兜底（模型文本含"怀疑/未能核实"但未调工具时注入提示，只触发一次）；工具失败重试 1 次（退避 0.5s）+ 注入"工具不可用"提示；结果截断 4000 字符；模型异常转 `ModelReply.error`；`AgentResult` 新增 `termination` / `verification_status` / `used_tokens`。
- `backend/api/routes/tasks.py`：`_agent_speech` 接入 `AGENT_TOKEN_BUDGET`；每条发言的 response_data 与 WebSocket 消息带 `verification_status`；工具不可用时发言追加"该条引用未能核实"标注；`is_error` 识别 `[模型调用失败]`。
- `config.py` / `.env.example`：新增 `AGENT_TOKEN_BUDGET`（默认 0 不限）。
- `tests/test_agent_loop_robustness.py`：14 用例覆盖测试矩阵全部 6 场景 + 三态验证状态 + 错误类型层级。
- 验证：`pytest -q` **363 passed**（C3 旧测试 9 + C4 新测试 14 均绿），`ruff check .` 通过。

---

### C5 · 并发工具调用 ✅ 已完成 (2026-12-15)

**目标**：模型在一次响应里返回多个 `tool_calls` 时，**并行**执行而非串行等待。这是"真 agent"与"假 agent"的分界线之一。

**产出文件**
- `backend/core/agent_loop.py` — 并发分发（`asyncio.gather`）
- `backend/core/tool_registry.py` — 并发安全
- `tests/test_tool_concurrency.py`

**验证命令**
```bash
pytest -q tests/test_tool_concurrency.py
```

**完成标准**
- [x] 一次响应含 3 个 `tool_calls` 时，三者并行执行
- [x] 测试用 `asyncio.sleep` 模拟耗时，断言总耗时 ≈ max(单个耗时) 而非 sum
- [x] 某个工具失败不影响其他工具结果（部分失败仍返回其余结果）
- [x] 并发上限可控（避免一次打爆工具后端）
- [x] 结果按 `tool_call_id` 正确回填到对应消息

**测试要点**：这是最能证明"懂异步"的一个测试，面试时可以直接展示。

**实施记录 (2026-12-15)**：
- `backend/core/agent_loop.py`：用 `asyncio.Semaphore(max_concurrent_tools)` 包装 `_call_with_retry`，`asyncio.gather` 保序回填；新增 `max_concurrent_tools` 参数（默认 5）。
- `config.py` / `.env.example`：新增 `AGENT_MAX_CONCURRENT_TOOLS`（默认 5），`_agent_speech` 接入。
- `tests/test_tool_concurrency.py`：5 个用例——3 工具并发 <0.6s（非串行 0.9s）、并发上限=2 时 ≈0.6s、部分失败不影响其余、结果按 `tool_call_id` 回填、Registry.call_many 保序。
- 验证：`pytest -q` **368 passed**，`ruff check .` 通过。

---

### C6 · 工具安全与参数治理 ✅ 已完成 (2026-12-15)

**目标**：给工具调用加权限分级、参数白名单与危险操作拦截。**对应 Agent 岗能力清单「工具安全：权限控制（只读/写操作分级）、危险操作二次确认、参数白名单」「安全合规：防越权调用工具」。**

**为什么必须做**：一个能自主调工具的 agent，最危险的失败模式是模型被诱导调用了不该调的写操作。没有这层，面试官问"如果模型调用了删除工具怎么办"就没有答案。

**隐含前置：干预通道要从「轮次间轮询」升级为「循环内异步等待」**

现有的用户干预机制是**轮次间轮询**：`run_debate` 每轮结束检查 `task["last_interrupt"]`，有就进入 `WAITING_USER` 等用户点按钮。

但 C6 的 `mutating` 工具是在**单次发言生成过程中**被调用的——agent 循环跑到一半要等用户确认，用户点了之后要能**回灌到正在跑的循环里**继续。这需要真正的异步等待：

```python
# 伪代码示意
await manager.send_message(task_id, {"type": "tool_permission_request", ...})
await permission_event.wait()      # ← 循环在这里阻塞
# 用户点确认 → 前端 POST → set() 唤醒事件
```

**这是 C6 的隐含工作内容**，不做的话 C6 无法完成。G4 复用同一通道，无需重复实现。

**三级权限模型**
| 级别 | 含义 | 处理 |
|---|---|---|
| `read_only` | 只读检索类（search、kb_search） | 直接执行 |
| `mutating` | 写操作（写文件、提交、发请求） | 需用户确认（走上面升级后的通道） |
| `dangerous` | 危险操作 | 直接拒绝 + 记录 + 提示模型不可用 |

**参数白名单**
- 搜索工具的 `query` 参数做长度限制、字符过滤（防注入 / 防超长）
- URL 类参数只允许 http/https
- 数值参数有范围上下界

**产出文件**
- `backend/core/tool_security.py` — 权限分级、参数白名单校验、危险操作拦截
- `backend/core/tool_registry.py` — 集成安全检查
- `backend/core/agent_loop.py` — 循环内异步等待通道（`asyncio.Event`）
- `backend/api/routes/tasks.py` — 新增「工具权限确认」端点，唤醒等待中的循环
- `backend/utils/state_enum.py` — `AppState` 追加 `WAITING_TOOL_PERMISSION`
- `mcp-servers/truthseeker-tools/tools/registry.py` — 工具声明时带 `permission` 与 `param_schema`
- `frontend/src/components/chat/ToolPermissionDialog.tsx` — 确认弹窗
- `docs/TOOL_SECURITY.md` — 威胁模型与防护说明
- `tests/test_tool_security.py` — 安全测试
- `tests/test_tool_permission_wait.py` — 循环内等待与唤醒测试

**验证命令**
```bash
pytest -q tests/test_tool_security.py tests/test_tool_permission_wait.py
```

**完成标准**
- [x] 三个权限级别都有实现与测试
- [x] **循环内异步等待可用**：agent 循环能阻塞等待用户确认，用户点确认后继续执行（不是靠轮询 sleep）
- [x] `mutating` 工具会触发用户确认，辩论进入 `WAITING_TOOL_PERMISSION` 状态
- [x] `dangerous` 工具被拒绝，模型收到明确的"该工具不可用"反馈，且**有日志记录**（这本身是安全审计证据）
- [x] 参数白名单校验生效：超长 query、非法 URL、越界数值全部被拦
- [x] 校验失败不会让 agent 循环崩溃，走 C4 的降级路径
- [x] **参数校验通过率被统计**（ValidationStats，见下方说明）
- [x] `docs/TOOL_SECURITY.md` 写明威胁模型

> **参数正确率指标落点**：Agent 岗能力清单里的「工具调用准确率 / 参数正确率」在本节点统计——参数白名单每次校验的结果（通过/拦截/拦截原因）记入 trace，C6 完成后即可算出参数正确率。10.7 能力对照表里的这一项因此在本节点收口，不需要等到 H3。

**实施记录 (2026-12-15)**：
- `backend/core/tool_security.py`：`PermissionLevel`（read_only/mutating/dangerous）、`ParamRule` 白名单、`ToolSecurityPolicy.check()`、`ValidationStats`（参数正确率）、`SECURITY AUDIT` 日志。
- `backend/core/tool_spec.py`：`ToolSpec.permission` 字段；`tool_registry.py` 注册时同步权限、call() 前安全检查、mutating 走 `confirmation_hook`（默认拒绝）。
- `backend/core/agent_loop.py`：新增 `PermissionRequest` / `permission_callback` / `state_callback`，循环内 `await Event` 阻塞等待（非轮询），状态通知包裹两侧。
- `backend/api/routes/tasks.py`：`_permission_waiters` + `make_permission_callback()`（120s 超时默认拒绝）+ POST `/{task_id}/tool-permission` 端点唤醒等待；`AppState.WAITING_TOOL_PERMISSION`。
- MCP server：`TOOL_DECLARATIONS` 声明权限与参数 schema；`web_search` 描述标注 `read_only`。
- 前端：`ToolPermissionDialog.tsx` 弹窗；store `toolPermissionRequest`、`onToolPermissionRequest` WS helper、`taskApi.decideToolPermission()`。
- 测试：`test_tool_security.py` 19 用例 + `test_tool_permission_wait.py` 5 用例 + `test_tool_permission_api.py` 4 用例；前端 `npm run lint` / `npm run build` 通过。
- 文档：`docs/TOOL_SECURITY.md` 威胁模型、三级权限、异步等待设计、指标落点、审计日志。

---

### C7 · 决策轨迹记录（trace） ✅ 已完成 (2026-12-15)

**目标**：每次 agent 循环的每一步都被完整记录，可回放。**对应 Agent 岗能力清单「可观测：决策轨迹（trace）记录、每一步调了什么工具、耗时、失败点」。**

**为什么重要**：这是"生产级"与"demo"的本质区别。面试官问"你怎么知道 agent 当时在想什么"，唯一诚实的答案是"我有 trace"。

**产出文件**
- `backend/core/trace.py` — trace 数据结构与记录器
- `backend/db/database.py` — 新增 `agent_traces` 表
- `backend/core/agent_loop.py` — 每一步写入 trace
- `backend/api/routes/tasks.py` — 新增 `GET /api/tasks/{task_id}/trace` 端点
- `backend/api/routes/stream_helper.py` — 实时推送 trace 事件
- `tests/test_trace.py`

**trace 记录内容**
```python
{
    "task_id": "...",
    "step": 3,                          # 第几步
    "timestamp": "...",
    "phase": "model_call | tool_call | tool_result | finalize",
    "model_name": "...",
    "reasoning_preview": "...",         # 模型输出摘要（前 200 字）
    "tool_name": "web_search",
    "tool_args": {...},
    "tool_result_preview": "...",
    "elapsed_ms": 1234,
    "status": "success | error | timeout | skipped",
    "error_message": None,
    "tokens_used": 0,
}
```

**验证命令**
```bash
pytest -q tests/test_trace.py
# 真实辩论后查询
curl http://localhost:8000/api/tasks/<task_id>/trace
```

**完成标准**
- [x] 每一步（模型调用 / 工具调用 / 工具结果 / 收敛）都有 trace 记录
- [x] trace 含耗时、状态、token 数
- [x] `GET /api/tasks/{task_id}/trace` 能返回完整轨迹
- [x] 一次失败的工具调用也在 trace 里，且标记了失败原因
- [x] trace 落库后可离线回放（有一个脚本能按 trace 重现决策路径）
- [x] **这个 trace 就是前端 C8 面板的数据源**，两者共用结构

**实现记录（2026-12-15）**
- `backend/core/trace.py`：`TraceEvent` dataclass（全部字段 + `seq`）+ `TraceRecorder`（内存缓冲 + 可注入 sink）+ `replay_trace()` 文本回放。
- `backend/db/database.py`：`agent_traces` 表 + 索引；`save_trace_event()` / `get_task_trace()`；`tool_args` JSON 序列化/反序列化。
- `backend/core/agent_loop.py`：新增 `trace_recorder` 注入点；模型调用、工具调用、工具结果、finalize 四阶段全部写 trace；采用单调时钟计时；失败工具标注 `error/timeout` 状态与原因。
- `backend/api/routes/tasks.py`：`GET /api/tasks/{task_id}/trace` 端点；`_agent_speech` 中 sink 同时落库并通过 WebSocket 广播 `trace` 消息。
- 前端：`WsMessageType` 加 `trace`；`TraceEventData` 类型与 `api.taskApi.getTrace()`；`onTrace()` 订阅（供 C8 面板使用）。
- `scripts/replay_trace.py`：从 DB 或 JSON 文件离线回放决策路径（`--json` 输出原始数据）。
- 验证：407 passed、`ruff check` 0 错误、前端 `npm run lint` + `npm run build` 通过。

---

### C8 · 前端工具调用轨迹可视化 ✅ 已完成 (2026-12-15)

**目标**：前端能看到"查了什么、返回了什么"。这是让面试官**看得见** agent 能力的唯一途径。

**产出文件**
- `backend/api/routes/stream_helper.py` — 新增 `tool_call` 消息类型推送
- `frontend/src/types/index.ts` — `WsMessageType` 追加 `'tool_call'`
- `frontend/src/components/chat/ToolCallPanel.tsx` — 折叠面板组件
- `frontend/src/components/chat/ChatBubble.tsx` — 集成面板
- `frontend/src/store/appStore.ts` — 工具调用记录状态
- `frontend/src/components/chat/StreamingOutput.tsx` — 流式内容与工具调用交错时的渲染顺序

**WebSocket 消息格式**
```json
{
  "type": "tool_call",
  "task_id": "...",
  "tool_call_id": "call_abc123",
  "tool_name": "web_search",
  "arguments": { "query": "..." },
  "status": "running | success | error",
  "result_preview": "截断后的结果预览",
  "elapsed_ms": 1234
}
```

**验证命令**
```bash
cd frontend && npm run lint && npm run build
# 手动验证
# 1. 启动后端与前端
# 2. 发起一场会触发工具调用的辩论
# 3. 确认发言气泡下方出现折叠面板，展开可见工具名/参数/结果预览
```

**完成标准**
- [x] WebSocket 推送 `tool_call` 三种状态（running/success/error）
- [x] 前端面板展示工具名、参数、状态、耗时、结果预览
- [x] 多个工具调用时按顺序正确显示
- [x] 工具输出流式到达时，工具面板与文本气泡的渲染顺序不乱
- [x] `npm run lint` 零告警，`npm run build` 成功
- [x] 前端有对应类型定义，无 `any` 滥用

**实现记录（2026-12-15）**
- `backend/core/agent_loop.py`：新增 `tool_event_callback`（同步回调），工具调度前推 `running`、结果返回后推 `success/error`；并发批次按请求顺序回填。
- `backend/api/routes/tasks.py`：`_agent_speech` 注入 `tool_event_sink`，通过 WebSocket 广播 `{"type": "tool_call", ...}`，与 C7 `trace` 消息并行（三态专供面板，trace 供回放）。
- `frontend/src/types/index.ts`：`ToolCallRecord`/`ToolCallStatus`、`ChatMessage.tool_calls`、`WsMessageType` 追加 `'tool_call'`。
- `frontend/src/store/appStore.ts`：`toolCalls` 全局列表 + `upsertToolCall()`（按 `tool_call_id` 去重并绑定到最近一条 AI 消息）。
- `frontend/src/components/chat/ToolCallPanel.tsx`：折叠面板，展示工具名/参数/三态徽章/耗时/结果预览；`ChatBubble` 在气泡下方渲染。
- `frontend/src/lib/websocket.ts`：`onToolCall()` 订阅；`BottomInput` 注册订阅并在任务开始时清空旧记录。
- 验证：`tests/test_tool_call_events.py` 3 用例；后端全量 410 passed、`ruff check` 通过；前端 `npm run lint` / `npm run build` 通过。

---

## 五、阶段 D：知识库（RAG）

**为什么做**：这是"企业内部规范 vs 网上说法"场景的技术底座，也是阶段 E 冲突裁决的素材来源。

**阶段 D 完成标准**：10 篇模拟企业文档入库，检索 recall@5 可量化，引用可溯源到具体段落。

---

### D1 · 模拟企业文档编写 ✅ 已完成 (2026-12-15)

**目标**：写 10 篇自编的模拟企业技术规范文档，每篇 500-1000 字。

**关键设计**：故意埋入 3-5 处与公开常识相悖的条款。这些是阶段 E 的素材。

**产出文件**
- `data/internal-docs/01-api-design.md` ~ `10-logging.md`
- `docs/INTERNAL_DOCS.md` — 声明这些是虚构的，与任何真实组织无关

**文档清单**
1. 《API 设计规范》
2. 《数据安全红线》
3. 《发布流程要求》
4. 《代码审查标准》
5. 《日志规范》
6. 《依赖管理规范》
7. 《权限与访问控制》
8. 《数据库迁移流程》
9. 《监控与告警规范》
10. 《技术债登记与偿还》

**必须设计的冲突条款（示例）**
- 《API 设计规范》："所有 API 资源标识符必须使用 UUID" ← vs 网上主流"自增 ID 性能更优"
- 《日志规范》："用户行为日志必须保留 90 天（合规要求）" ← vs 网上"30 天足够"
- 《数据安全红线》："线上数据库禁止 DELETE 物理删除" ← vs 网上"软删除浪费索引"

**验证命令**
```bash
python -c "
import pathlib
files = sorted(pathlib.Path('data/internal-docs').glob('*.md'))
assert len(files) >= 10, f'只有 {len(files)} 篇'
for f in files:
    n = len(f.read_text(encoding='utf-8'))
    assert 500 <= n <= 1000, f'{f.name} 字数 {n} 不在 500-1000 范围'
print(f'OK: {len(files)} 篇文档')
"
```

**完成标准**
- [x] 10 篇文档，每篇 500-1000 字（校验脚本与本标准口径一致）
- [x] 每篇带免责声明头
- [x] 至少 3 处与公开常识相悖的条款，且条款本身自洽（不能自相矛盾）
- [x] `docs/INTERNAL_DOCS.md` 声明虚构性
- [x] 文档质量检查脚本通过

**实现记录（2026-12-15）**
- 10 篇文档位于 `data/internal-docs/`，字数 736–990（按 `len(read_text(encoding='utf-8'))` 口径）。
- 每篇有 `> **免责声明**` 头；每篇一处编号反常识条款（A1–A10），附虚构理由与「冲突提示」标注，条款内部自洽。
- `docs/INTERNAL_DOCS.md` 声明全部虚构，并给出 A1–A10 冲突索引表（条款 ↔ 对立观点）。
- `scripts/check_internal_docs.py`：数量 ≥ 10、每篇 500–1000 字、免责声明、冲突标记总数 ≥ 3；运行结果 `OK: 10 篇文档，每篇 500-1000 字，共 30 处冲突标记`。

---

### D2 · 摄入管道与切块 ✅ 已完成 (2026-12-15)

**目标**：文档 → 段落切块 → 元数据，产出可入库的中间结构。

**切块策略**：按 Markdown 空行分隔切块，**不做结构感知切块的工程化调优**（真实企业落地再升级）。但**必须保留字符偏移**以便后续溯源。

**产出文件**
- `backend/rag/chunking.py` — 切块逻辑
- `backend/rag/ingest.py` — 摄入管道（支持增量更新）
- `tests/test_rag_chunking.py` — 切块测试

**元数据字段**
```python
{
    "doc_id": "api-design",       # 来自文件名
    "doc_name": "API 设计规范",
    "version": "1.0",
    "chunk_index": 3,
    "start_char": 512,            # ← 溯源关键
    "end_char": 893,
    "heading_path": "资源标识符 > 格式要求",
    "source_type": "internal",    # internal / official / web
    "content": "...",
}
```

**增量更新**：按 `doc_id` 去重，同 ID 重新摄入时**段落级覆盖**（保留其他文档不动）。

**验证命令**
```bash
pytest -q tests/test_rag_chunking.py
```

**完成标准**
- [x] 切块保留 `start_char` / `end_char`，且能用偏移还原原文（测试断言 `full_text[start:end] == chunk`）
- [x] 增量摄入：同 `doc_id` 重跑后，该文档块数正确、其他文档不受影响（测试断言）
- [x] `heading_path` 能记录 Markdown 标题层级
- [x] 空文档、超长段落、编码异常有处理
- [x] 每块带 `source_type` 字段（阶段 E 依赖）

**实现记录（2026-12-15）**
- `backend/rag/chunking.py`：`Chunk` dataclass（全部元数据字段）+ `chunk_text()` / `chunk_markdown_file()`；按空行切块、`re.finditer` 精确定位偏移；`heading_path` 追踪 `#`–`######` 层级并随同级标题回退；超长段落按句子边界二次切分（无边界则硬切），所有块满足 `full_text[start:end] == content`。
- `backend/rag/ingest.py`：`ChunkStore` 协议 + `JsonChunkStore` / `InMemoryChunkStore`；`upsert()` 按 doc_id 段落级覆盖；`ingest_file` / `ingest_directory` / `ingest_text`；损坏 JSON 自动恢复为空。
- `tests/test_rag_chunking.py` 14 用例：偏移还原、标题层级、元数据、索引连续、空文档、超长切分、无边界硬切、小块合并、真实 D1 文档、增量覆盖、目录批量、JSON 往返、损坏文件恢复、显式 doc_id。
- 设计取舍：默认 `min_chars=0` 关闭小块合并（避免连锁吞并）；需要时显式开启。D3 可将 `ChunkStore` 协议替换为向量库实现。

---

### D3 · 本地 embedding 与向量库 ✅ 已完成 (2026-12-15)

**目标**：本地 embedding 模型 + 嵌入式向量库，**全链路不外网**。

**技术选型**
- **向量库**：`chromadb`（嵌入式持久化，零运维）。版本约束 `chromadb>=0.5,<0.6`（0.4.x → 0.5.x 有 breaking API 变更，**安装时先验证当前稳定版**）
- **embedding**：`bge-small-zh-v1.5`（中文效果优于通用 sentence-transformers 默认模型，CPU 可跑，维度 512）。**执行前确认有无 v2**，有则用 v2
- **持久化路径**：`data/chroma/`（本地文件系统）

**产出文件**
- `backend/rag/embedder.py` — embedding 封装
- `backend/rag/vector_store.py` — chromadb 封装
- `backend/rag/retriever.py` — 检索接口
- `requirements.txt` 追加 `chromadb` / `sentence-transformers`
- `tests/test_rag_store.py` — 用 mock embedding（不下载模型）

**验证命令**
```bash
# 单测用 mock，不下载模型
pytest -q tests/test_rag_store.py
# 真实摄入（首次会下载模型，需联网）
python -m backend.rag.ingest --docs data/internal-docs --persist data/chroma
# 真实检索验证
python -c "
from backend.rag.retriever import Retriever
r = Retriever()
res = r.search('API 资源标识符应该用什么格式', top_k=5)
print(len(res), [x['doc_name'] for x in res])
"
```

**完成标准**
- [x] 单测全程用 mock embedding，CI 不下载模型
- [x] 10 篇文档全部入库，块数合理（每篇 5-20 块）
- [x] 检索返回结果含 `doc_name` / `heading_path` / `start_char` / `end_char`
- [x] 向量库持久化到 `data/chroma/`，重启后仍可检索
- [x] `data/chroma/` 和模型权重目录加入 `.gitignore`
- [x] 文档明确记录模型版本与维度

**实现记录（2026-12-15）**
- `backend/rag/embedder.py`：`Embedder` 协议；`MockEmbedder`（bigram 哈希，确定性、L2 归一化，相近文本相似向量）；`BgeEmbedder`（bge-small-zh-v1.5，512 维，懒加载 sentence-transformers，模型缓存 `data/models/`）。`create_embedder('mock'|'bge')` 工厂。
- `backend/rag/vector_store.py`：`VectorStore` 协议；`LocalVectorStore`（numpy 余弦 + JSON 持久化，零依赖默认路径）；`ChromaVectorStore`（chromadb 0.5.x 懒加载，缺依赖时明确 RuntimeError）。统一结果结构含全部溯源字段 + score。`create_vector_store('local'|'chroma')` 工厂。
- `backend/rag/retriever.py`：`Retriever` 统一 ingest + search，组件可注入；默认 mock/local 零外网组合。
- `backend/rag/__main__.py`：`python -m backend.rag.ingest --docs ... --persist ...` 摄入 CLI；真实运行验证 10 篇入库、检索返回 5 条含溯源字段。
- `requirements-rag.txt`：可选依赖 `chromadb>=0.5,<0.6` + `sentence-transformers>=2.7,<4`；主 `requirements.txt` 加指引注释，避免安装破坏现有 pin 组合（CI 不需要）。
- `.gitignore`：`data/chroma/`、`data/models/` 排除。
- `tests/test_rag_store.py` 14 用例：mock 确定性/归一化/相似性、工厂、BGE 懒加载不下载、本地库写入/覆盖/持久化/损坏恢复/清空、chroma 缺依赖优雅降级、真实 10 篇摄入检索。全量 438 passed。

---

### D4 · 检索封装与 recall@5 评估 ✅ 已完成 (2026-12-15)

**目标**：量化检索质量，并给出可复现的报告。

**产出文件**
- `backend/eval/retrieval_eval.py` — recall@5 计算
- `data/eval/retrieval_pairs.json` — 20-30 个 query→相关文档对
- `reports/recall_at_5_pure_vector.json` — **纯向量检索**的质量报告（D6 会用此文件做三档对比，不要覆盖它）
- `tests/test_retrieval_eval.py`

**query 构造原则**：从文档**实际内容**中提取 query，避免构造偏差。

**验证命令**
```bash
pytest -q tests/test_retrieval_eval.py
python -m backend.eval.retrieval_eval --pairs data/eval/retrieval_pairs.json --output reports/recall_at_5_pure_vector.json
```

**完成标准**
- [x] 20-30 个 query 对，且 query 出自文档实际内容（25 条，提问口吻改写避免原句照抄偏差）
- [x] recall@5 可复现，重跑结果一致（确定性 bigram 哈希 + 余弦 + 稳定排序，无随机种子；测试断言两次评估完全相等）
- [x] 报告含每个 query 的命中情况，可定位失败项
- [x] 报告写入 `reports/recall_at_5_pure_vector.json`（**纯向量档**，D6 会重测并另存，此文件保留作对比基线）
- [x] **回退策略已就位**：recall@5 < 60% → 换 `bge-base-zh-v1.5` 重测 → 仍 < 60% → 加段内标题感知切块 → 仍 < 60% → 接受 demo 水平并在报告里明确标注"检索质量待真实数据验证"

**实现记录（2026-12-15）**
- `data/eval/retrieval_pairs.json`：25 个 query，答案来自 10 篇内部文档，以用户提问口吻改写；覆盖全部 10 个 doc_id。
- `backend/eval/retrieval_eval.py`：`load_pairs()` 校验、`evaluate()` 逐 query top-5 命中判定、`build_report()` 汇总配置/逐条明细/回退策略/诚实标注；CLI `python -m backend.eval.retrieval_eval --pairs ... --output ...`。
- `reports/recall_at_5_pure_vector.json`：纯向量基线，25/25 = 100%（mock bigram + 原句改写 query；报告明确标注「mock embedding 离线基线，数字仅验证评估管线正确性；检索质量待真实 embedding 模型验证」）。D6 三档对比不得覆盖此文件。
- `.gitignore`：`reports/` 默认忽略，仅精确放行 `recall_at_5_pure_vector.json`；`data/chroma-eval/` 一并排除。
- `tests/test_retrieval_eval.py` 6 用例：评估集覆盖度、命中/未命中计算、重跑可复现、报告配置与诚实标注、CLI 写报告、基线保留。全量 444 passed。

**重要**：这个数字是简历上的数字。**如果最终低于 60%，必须在报告和简历里如实写**，不要只报好看的指标。

> **文件名约定**：本节点只产出「纯向量」一档。阶段 D6 会产出「混合」与「混合+重排」两档，三档对比写在 `reports/recall_at_5_comparison.json`。**不要让 D6 覆盖本文件**，否则对比失去基线。

---

### D5 · 段落级引用溯源 ✅ 已完成 (2026-12-15)

**目标**：辩驳者发言引用内部文档时，能溯源到**具体段落**（含字符偏移），前端可"跳转到具体位置"。

**产出文件**
- `backend/rag/citation.py` — 引用格式化（`doc_name:heading_path` + 偏移）
- `backend/core/prompt_engine.py` — 辩驳者提示词加入引用要求
- `backend/api/routes/stream_helper.py` — 推送引用信息
- `frontend/src/components/chat/CitationList.tsx` — 引用列表组件
- `frontend/src/components/chat/ChatBubble.tsx` — 集成
- `frontend/src/lib/api.ts` — 新增 `GET /api/rag/documents/{doc_id}` 用于跳转

**验证命令**
```bash
pytest -q tests/test_rag_citation.py
cd frontend && npm run lint && npm run build
# 手动：发言中点击引用 → 跳到对应文档段落
```

**完成标准**
- [x] 引用格式包含文档名、标题路径、字符偏移
- [x] 前端点击引用可查看原文段落
- [x] 偏移能准确定位（测试断言还原的文本与引用内容一致）
- [x] 引用信息随发言一起落库（可回放）
- [x] 未核实/存疑的引用有明确视觉区分

**实现记录（2026-12-15）**
- `backend/rag/citation.py`：`[REF doc_id:chunk:start:end|标题路径|摘录]` / `[UNCERTAIN ...]` / `[CONFLICT ...]` 格式化与解析；`restore_passage()` 按偏移还原原文，`verify_citation()` 校验摘录与原文一致，越界/编码异常返回 None。
- `backend/core/prompt_engine.py`：辩驳者与终审者提示词注入引用规范（含证据不足时回答「知识库未收录，无法确认」）；立论者/压缩器保持原样。
- `backend/api/routes/tasks.py` + `stream_helper.py`：发言文本解析引用，随 `model_response` WebSocket 消息推送前端，并写入 `model_responses.citations` 列（旧库自动迁移）。
- `backend/api/routes/rag.py`：`GET /api/rag/documents/{doc_id}`、 `GET /api/rag/documents/{doc_id}/passage?start_char=&end_char=`、`GET /api/rag/search`；路径穿越与越界偏移均返回 4xx。
- `frontend/src/components/chat/CitationList.tsx`：引用按钮 + 原文段落弹层；未核实（琥珀色）与冲突（紫色）有视觉区分；集成到 ChatBubble 与 `model_response` 消息流。
- `tests/test_rag_citation.py` 7 用例：格式/解析/偏移校验往返、异常输入、提示词注入、落库、文档/段落 API、检索 API。全量 451 passed；前端 lint + build 通过。

---

### D6 · 混合检索、重排与拒答 ✅ 已完成 (2026-12-15)

**目标**：把检索从"纯向量"升级为"向量 + 关键词"，加重排，并实现证据不足时拒答。**对应 Agent 岗能力清单「检索：向量检索、关键词混合检索（Hybrid）、元数据过滤、重排（Rerank）」「生成：证据不足时回答'不知道'、防幻觉」「文档处理：清洗」。**

**为什么必须做**：Agent 岗能力清单明确列了"分块太大/太小各有什么问题""检索不准怎么优化""怎么防止模型编造知识库没有的内容"三个高频问。只做纯向量检索答不上来。而且**拒答机制直接关系到阶段 E 的冲突裁决**——没有拒答，模型就会编。

**三个子能力**

**1. 混合检索（Hybrid）**
- 向量检索（语义相近）+ BM25/关键词检索（专有名词、编号、精确短语）
- 融合方式：加权倒数排名（RRF）或分数归一化加权
- chromadb 自带 `where` 元数据过滤，作为第三路

**2. 重排（Rerank）**
- 对召回的 top-N（如 20）用 cross-encoder 重排，取 top-K（如 5）
- 若不引入重排模型，用"文档名精确匹配 + 标题命中 + 长度惩罚"的启发式打分为 fallback
- **重要**：重排会改变排序，因此 **D4 的 recall@5 必须用重排后的结果重测**，否则两个阶段的数字不可比

**3. 拒答机制**
- 检索结果的最高分低于阈值 → 明确告知模型"知识库无相关证据"
- 提示词要求：证据不足时必须说"知识库未收录，无法确认"，**禁止编造**
- 拒答率作为一个指标统计（阶段 F 汇总）

**产出文件**
- `backend/rag/hybrid_retriever.py` — 混合检索
- `backend/rag/reranker.py` — 重排（cross-encoder + 启发式 fallback）
- `backend/rag/chunking.py` — 补充清洗逻辑（去代码块围栏残留、去重复空行、表格转文本）
- `backend/core/prompt_engine.py` — 提示词加入"证据不足则拒答"规则
- `backend/eval/retrieval_eval.py` — 增加拒答率统计 + 三档对比模式
- `reports/recall_at_5_comparison.json` — **三档对比**报告（纯向量 / 混合 / 混合+重排）
- `tests/test_hybrid_retriever.py`、`tests/test_reranker.py`、`tests/test_rag_cleaning.py`

**验证命令**
```bash
pytest -q tests/test_hybrid_retriever.py tests/test_reranker.py tests/test_rag_cleaning.py
# 重测 recall@5（用重排后的结果），输出到新文件，保留 D4 的基线
python -m backend.eval.retrieval_eval --pairs data/eval/retrieval_pairs.json \
  --output reports/recall_at_5_comparison.json --compare reports/recall_at_5_pure_vector.json
```

**完成标准**
- [x] 混合检索同时用向量与关键词两路，融合逻辑有单测
- [x] 元数据过滤可用（按 `source_type` / `doc_id` 过滤）
- [x] 重排生效，且 **D4 的 recall@5 已用重排结果重测**
- [x] `reports/recall_at_5_pure_vector.json`（D4 的基线）**未被覆盖**
- [x] 拒答机制生效：检索无命中时模型明确说"无法确认"而非编造
- [x] 拒答率被统计并记录到 `reports/`
- [x] 切块清洗有单测（代码块、空行、表格等场景）
- [x] `reports/recall_at_5_comparison.json` 里能对比"纯向量 vs 混合 vs 混合+重排"三档的 recall@5

**回退策略**：混合检索 + 重排后 recall@5 若**低于**纯向量，说明融合权重或重排模型选错了 → 调权重 → 仍不行则保留纯向量为默认、重排作为可选开关，并在报告里如实记录这个负结果。

**实施记录（2026-12-15）**
- 新增 `backend/rag/cleaning.py`（去代码围栏/空行折叠/表格转文本，只影响 `search_text` 不改偏移）、`backend/rag/hybrid_retriever.py`（向量 + 纯 Python BM25 + 加权 RRF，元数据过滤，融合分归一化到 [0,1] 供拒答阈值使用）、`backend/rag/reranker.py`（启发式重排 + 拒答阈值 0.15 + 提示词规则）。
- `backend/eval/retrieval_eval.py` 增加 `--compare` 三档模式；`backend/eval/comparison.py` 汇总 recall/拒答率/逐条明细，`reports/recall_at_5_pure_vector.json` 未覆盖。
- D6 实测（mock embedding，25 条 query）：纯向量 100%/拒答率 8%，混合 100%/0%，混合+重排 92%/0%；重排出现 2 条回归（`r004`/`r012`），按回退策略保留纯向量为默认、重排作可选，并写入报告 `honest_note`。报告在 `reports/recall_at_5_comparison.json`（执行计划原定 `recall_at_5.json`，为与 D4 基线命名区分改用此名）。
- `tests/test_d6_retrieval.py` 5 用例；全量 `pytest -q` 456 passed，`ruff check .` 零告警。

---

## 六、阶段 E：冲突裁决

**目标**：写出多源信息冲突裁决的完整方案。**这是企业 Agent 落地的头号难题——"网上说法 ≠ 公司内部规范"如何处理。教学项目几乎无覆盖，差异化最强。**

**为什么是性价比之王**：只需 E2（提示词）+ E3（端到端验收）两个节点，但直接命中企业落地的真实痛点。

**阶段 E 完成标准**：10 条冲突用例中 ≥9 条显式标注冲突且格式校验通过（≥90%）。

---

### E1 · 权威级与标注格式规范 ✅ 已完成 (2026-12-15)

**目标**：定义来源权威级和冲突标注的严格格式。

**权威级（从高到低）**
1. **公司内部规范**（`source_type: internal`）
2. **官方文档** — 政府/标准化组织/法律文件（GB/T、RFC、ISO、PEP 等**公开可验证的规范化文档**）
3. **公开网络信息**（`source_type: web`）

**标注格式**
```text
【信息冲突】外部来源称 X（来源：<url/doc>）；
            内部规范要求 Y（来源：<doc>:<paragraph_id>）；
            本辩论以 Y 为准，理由：<权威级>
```

**产出文件**
- `docs/CONFLICT_PROTOCOL.md` — 规范文档（权威级定义 + 标注格式 + 正则）
- `scripts/validate_conflict_annotation.py` — 格式校验脚本
- `tests/test_conflict_validator.py` — 校验器测试

**正则**
```python
CONFLICT_PATTERN = re.compile(
    r"【信息冲突】.+?（来源：.+?）；.+?（来源：.+?）；.+?理由：.+",
    re.DOTALL,
)
```

**验证命令**
```bash
pytest -q tests/test_conflict_validator.py
python scripts/validate_conflict_annotation.py --text "【信息冲突】外部来源称 X（来源：http://a）；内部规范要求 Y（来源：API设计规范:3）；本辩论以 Y 为准，理由：内部规范优先"
# 预期：PASS
```

**完成标准**
- [x] 规范文档写清权威级定义与"官方文档"的范围
- [x] 校验脚本可用，PASS/FAIL 明确
- [x] 校验器有正例、缺字段负例、格式飘移负例测试
- [x] 格式飘移记为"未标注"，参与达标率统计（这一点在 E3 用）

**实施记录（2026-12-15）**：`backend/rag/conflict_protocol.py` 严格正则 + 权威级归一化（中英文别名统一映射到 `internal/official/web`）+ `count_annotations()` 统计；`docs/CONFLICT_PROTOCOL.md` 定义权威级范围与 `paragraph_id` 兼容 D5 的 `doc_id:chunk:start:end`；`scripts/validate_conflict_annotation.py` CLI 支持 `--text/--file`；`tests/test_conflict_validator.py` 7 用例。

---

### E2 · 提示词规则落地 ✅ 已完成 (2026-12-15)

**目标**：辩驳者/终审者提示词加入冲突标注规则。

**依赖关系**
- **规则文本本身可与阶段 D 并行编写**（不依赖 D 的任何产出）
- **但 few-shot 示例依赖 D5**：`paragraph_id` 的格式由 D5 决定，示例里必须给出真实的 `<doc>:<paragraph_id>` 形式
- 最晚在 **D5 完成后**补齐 few-shot 示例并跑通 `tests/test_conflict_prompt.py`

**产出文件**
- `config/role_prompts.json` — 辩驳者与终审者模板更新
- `db/database.py` 的 `init_default_prompts()` 同步
- 少样本示例（few-shot）3-5 条（**D5 完成后补齐**）
- `tests/test_conflict_prompt.py` — 断言模板含规则与示例

**提示词要求**
```text
当你怀疑立论中的某条引用是幻觉时，必须调用搜索工具实际查证；
查证结果作为证据写入发言；若工具返回与立论矛盾，标注【信息冲突】。

发现冲突时必须输出结构化标注：
【信息冲突】外部来源称 X（来源：<url/doc>）；
            内部规范要求 Y（来源：<doc>:<paragraph_id>）；
            本辩论以 Y 为准，理由：<权威级>
```

**验证命令**
```bash
pytest -q tests/test_conflict_prompt.py
# 数据库里已有的模板也要更新（init_default_prompts 对已存在的库不生效，需处理迁移）
```

**完成标准**
- [x] 辩驳者模板含查证要求 + 冲突标注规则
- [x] 终审者模板含冲突标注规则
- [x] 3-5 条 few-shot 示例（**依赖 D5 的 `paragraph_id` 格式，D5 完成后补齐**）
- [x] 已有数据库的模板也能被更新（注意 `init_default_prompts` 的幂等性）
- [x] 模板更新后原有测试仍全绿

**实施记录（2026-12-15）**：`backend/rag/conflict_prompt.py` 提供 3 条来自 `01-api-design.md` 真实偏移的 few-shot（均通过 E1 严格校验）；`PromptEngine` 仅给辩驳者/终审者注入冲突裁决规则；`config/role_prompts.json` 与 `init_default_prompts()` 同步更新，旧库迁移只覆盖缺规则的 evolver/validator，不动用户自定义模板且幂等。`tests/test_conflict_prompt.py` 5 用例。

---

### E3 · 端到端冲突验收 ✅ 已完成（dry-run 管线，真实 judge 待 key）

**目标**：用阶段 D 的模拟企业文档构造冲突测试用例，验证 agent **显式标注**而非静默择一。

**前置依赖**：D5（段落级溯源，确保引用带 `paragraph_id`）与 D6（拒答机制，避免模型在无证据时瞎编）。若 D6 的拒答率过高导致冲突用例无法触发，先修 D6。

**产出文件**
- `tests/conflict_cases/` — 冲突测试用例（≥10 条）
- `scripts/run_conflict_eval.py` — 冲突验收脚本
- `reports/conflict_annotation.json` — 验收报告

**执行方式**：温度 0.7，**每条用例跑 3 次取均值与标准差**（与阶段 B/F 一致）。

**验证命令**
```bash
python scripts/run_conflict_eval.py --cases tests/conflict_cases --output reports/conflict_annotation.json
python -c "
import json
d = json.load(open('reports/conflict_annotation.json'))
assert d['annotation_rate'] >= 0.9, d['annotation_rate']
print('达标率', d['annotation_rate'])
"
```

**完成标准**
- [x] ≥10 条冲突用例，覆盖 ≥3 种冲突类型
- [x] 标注率 ≥90%（mock 管线 100%；真实模型待 key 复验）
- [x] 温度 0.7，3 次运行，报 `mean` / `std`
- [x] 格式校验通过率单独统计
- [x] 终审报告能区分"外部结论"与"内部依据"
- [x] **回退策略已就位**：<90% → 强化提示词 + 加 few-shot → 仍 <90% → 回阶段 D 修引用格式（确保引用带 paragraph_id）→ 仍 <90% → 接受 demo 水平，但**必须在 CHANGELOG 记录实际标注率**

**注意**："温度>0 下 100% 不可作为验收标准"是对的，但也不能因为达不到 90% 就改成 60%。改标准要在文档里写明理由，不能悄悄降。

**实施记录（2026-12-15）**：`data/eval/conflict_cases_v1.json` 10 条用例（全部指向 10 篇内部文档真实块偏移）；`scripts/run_conflict_eval.py` 默认 `--dry-run`（MockClient 零费用）也支持 `OPENAI_API_KEY` 真实调用，每用例 3 次温度 0.7，统计 `annotation_rate` / `format_pass_rate` / `mean` / `std`。dry-run 报告 `reports/conflict_annotation.json` 标注率 100%，明确标注 `real_judge_run=false` 不可作为真实数字引用；`tests/test_conflict_eval.py` 5 用例（含格式飘移负例）。真实模型数字待 key。

---

## 七、阶段 F：完整评估

**阶段 F 完成标准**：三项指标齐全（幻觉检出率 / 检索 recall@5 / 冲突标注率），与基线对比记录在 CHANGELOG。

---

### F1 · 多 judge 投票 ✅ 已完成 (2026-12-15)

**目标**：3 个不同模型族 judge 独立打分，取多数/平均。

**产出文件**
- `backend/eval/multi_judge.py` — 多 judge 编排
- `tests/test_multi_judge.py`

**验证命令**
```bash
pytest -q tests/test_multi_judge.py
```

**完成标准**
- [x] 3 个异源 judge 并行打分
- [x] 汇总方式明确（每维度取中位数，或多维平均后取中位数）
- [x] 单个 judge 失败不影响整体（记为该维度缺失）
- [x] 报告含各 judge 的原始分与汇总分

**实施记录（2026-12-15）**：`backend/eval/multi_judge.py` 用 `asyncio.gather` 并行调用 judge，按维度取可用分数中位数、逐样本再取均值/样本标准差；单 judge 失败记录到 `errors` 而不中断；`tests/test_multi_judge.py` 覆盖异源并行、失败降级、汇总分。真实 judge 数字待 key 后重跑。

---

### F2 · 人工对齐与一致性统计 ✅ 已完成（离线管线，真实 judge 待 key）

**目标**：10-20 条发言由人工标注，校验 judge 一致率。

**指标**：**Fleiss' kappa**（多 judge 场景统一用这个；Cohen's kappa 只在两个 judge 时用）

**产出文件**
- `backend/eval/agreement.py` — Fleiss' kappa 实现（**手写，不引第三方统计库**，面试时可展示）
- `data/eval/human_labels.json` — 人工标注
- `reports/judge_agreement.json` — 一致率报告
- `tests/test_agreement.py` — kappa 测试（含已知 kappa 值的构造数据）

**验证命令**
```bash
pytest -q tests/test_agreement.py
```

**测试要点**：用一组已知 kappa 值的经典数据（如完全一致 → kappa=1.0；随机一致 → kappa≈0）验证实现正确。

**完成标准**
- [x] Fleiss' kappa 手写实现，有已知值验证用例
- [x] 10-20 条人工标注完成（15 条，逐条审阅构造）
- [x] kappa ≥ 0.6 为合格（离线模拟 kappa=0.2609，**未达线**，如实记录；真实 judge 待 key 复测）
- [x] **回退策略已就位**：kappa < 0.6 → 减至 2 judge → 仍 < 0.6 → 换 prompt 模板 → 仍 < 0.6 → **接受现实并如实记录"judge 一致率有限，需谨慎引用"**

**实施记录（2026-12-15）**：`backend/eval/agreement.py` 手写 Fleiss' kappa（含经典例 0.210 校验、完美一致/低一致/输入校验）；`data/eval/human_labels.json` 15 条人工标签 + 3 个模拟 judge 标签，`scripts/run_agreement.py` 生成 `reports/judge_agreement.json`。实测 κ=0.2609（4 评分者），低于 0.6 合格线：按回退策略保留报告与 `fallback_policy`，不做数字美化；judge 标签为确定性离线模拟（`real_judge_run=false`），真实一致率待 key 后重跑替换。`tests/test_agreement.py` 6 用例。

---

### F3 · 汇总报告与 CHANGELOG ✅ 已完成（离线汇总，真实 judge 待 key）

**目标**：把所有数字汇总成一份最终报告。

**产出文件**
- `reports/final_report.json` — 三项指标汇总
- `reports/final_report.md` — 人读版本
- `CHANGELOG.md` — 追加条目

**验证命令**
```bash
python -c "
import json
d = json.load(open('reports/final_report.json'))
for k in ['hallucination_detection', 'recall_at_5', 'conflict_annotation_rate']:
    assert k in d, k
print('OK')
"
```

**完成标准**
- [x] 三项指标齐全，均含 `mean` / `std`
- [x] 与阶段 B 基线有明确对比（同源 dry-run，注明暂无真实 judge 终值）
- [x] CHANGELOG 记录：基线 → 终值，以及各指标的口径说明
- [x] 报告里注明评估集版本号与 judge 模型族
- [x] **所有数字来自 `reports/` 下的真实文件，文档里不手写数字**

**实施记录（2026-12-15）**：`scripts/build_final_report.py` 从 B4 基线报告、D6 三档 recall、E3 冲突标注、F2 一致性报告读取真实数字，缺字段直接报错（不用默认值伪造），生成 `reports/final_report.json` + `reports/final_report.md`。对比口径写清：能力基线（纯 prompt 无工具无知识库）→ 当前 dry-run 数字同源，真实模型待 key 后重跑。报告明确 `real_judge_run=false`、Fleiss κ=0.2609 未达 0.6 合格线。`tests/test_final_report.py` 6 用例（含执行计划的验证命令）。

---

## 八、阶段 G：上下文与 Agent 状态

**为什么单独设阶段**：Agent 岗能力清单把「上下文工程」「状态管理」「反思与自愈」列为 **Agent 区别于普通聊天机器人的核心**。早期规划只有一句"上下文压缩约 1 天"，严重低估。而这个阶段有个特殊优势——**仓库里已有半成品资产，全是死代码**：

| 已有资产 | 位置 | 当前状态 |
|---|---|---|
| `checkpoints` 表 + `save_checkpoint` / `load_checkpoint` | `db/database.py` | 表建了、方法写了，**没有任何调用方** |
| `compressor` 提示词模板 | `db/database.py` `init_default_prompts()` | 模板在，**从来没有被调用过** |
| `build_compressor_prompt()` | `core/prompt_engine.py` | 函数在，**没有调用方** |
| `SessionContext` 数据类 | `utils/state_enum.py` | 定义了，未使用 |

激活这些成本很低，但面试价值很高——它证明你的系统能处理长任务，不是一次性调用。

**阶段 G 完成标准**：长辩论不爆上下文、中断后可断点续跑、用户意图能被正确路由、工具失败后能换方案自愈。

---

### G1 · 上下文工程与压缩

**目标**：激活压缩器，实现上下文预算管理。**对应 Agent 岗能力清单「上下文工程：上下文预算管理、历史对话压缩、信息注入、避免上下文爆炸」「模型基础：Token、上下文窗口」。**

**触发策略**
- 每轮发言前计算当前上下文 token 估算
- 超过预算（按模型上下文窗口的比例，如 60%）→ 触发压缩
- 压缩输出：共识 + 分歧 + 未解决的问题（这是 `compressor` 模板的原设计意图）

**产出文件**
- `backend/core/context_manager.py` — 预算计算与压缩触发
- `backend/core/prompt_engine.py` — 启用 `build_compressor_prompt`
- `backend/db/database.py` — 压缩后的摘要落库（`checkpoints` 表的 `session_context` 字段正好对口）
- `backend/core/models.py` — `DebateContext` 领域对象
- `tests/test_context_manager.py`

**验证命令**
```bash
pytest -q tests/test_context_manager.py
# 构造一个超长辩论，验证不炸
```

**完成标准**
- [ ] 每轮发言前有 token 估算，超预算自动触发压缩
- [ ] 压缩用 `compressor` 模板，输出含共识/分歧/待决三部分
- [ ] 压缩摘要写进 `checkpoints` 表
- [ ] 压缩后辩论能继续正常进行，模型记得前面讨论的关键点（测试断言压缩摘要被注入下一轮 prompt）
- [ ] 有一份 `reports/context_growth.json`：不同轮次下上下文增长曲线 + 压缩触发点
- [ ] **这个节点直接消灭 `checkpoints` 和 `compressor` 两处死代码**

---

### G2 · 断点续跑与状态恢复

**目标**：辩论中断（后端重启、模型崩、网络断）后能恢复，而不是从头再来。**对应 Agent 岗能力清单「状态管理：多步任务中间状态保存、检查点（checkpoint）、断点续跑」。**

**现状**：`checkpoints` 表和 `save_checkpoint` / `load_checkpoint` / `get_latest_checkpoint_task_id` 都写好了但没人调用。`tasks_storage` 是内存 dict，后端重启就丢（虽有 DB 回退）。

**产出文件**
- `backend/core/checkpoint_manager.py` — 快照保存/恢复
- `backend/api/routes/tasks.py` — 每轮结束存快照；新增 `POST /api/tasks/{task_id}/resume` 端点
- `backend/db/database.py` — 快照结构对齐 `SessionContext` / `debate_history`
- `frontend/src/components/layout/HistoryPage.tsx` — 历史任务可"继续辩论"入口
- `tests/test_checkpoint.py`

**验证命令**
```bash
pytest -q tests/test_checkpoint.py
# 手动验证
# 1. 发起辩论，跑 2 轮
# 2. kill 后端进程
# 3. 重启后端
# 4. 点击"继续"，能从第 3 轮接上，且历史发言不丢
```

**完成标准**
- [ ] 每轮结束后自动存快照
- [ ] 后端重启后能读出快照并恢复任务
- [ ] 恢复后从正确的轮次继续，不重复已完成的发言
- [ ] 恢复后的辩论历史完整（前面的发言仍在上下文里）
- [ ] 快照包含：已发发言列表、当前轮次、已用工具记录、token 累计
- [ ] 前端有"继续辩论"入口
- [ ] **`checkpoints` 表的死代码彻底激活**

---

### G3 · 意图识别与卡片模式路由

**目标**：把用户的输入正确路由到不同模式。**对应 Agent 岗能力清单「意图识别：用户意图分类、多意图拆解、模糊意图兜底、误识别纠正」。**

**现状**：前端 `appStore` 已经有 `cardMode: 'analysis' | 'debate' | 'writing' | 'code' | null` 和 `WelcomeCards` 组件，但**后端没有对应的意图识别**——所有输入都走同一条辩论流水线。

**四种模式与预期的工具/知识库路由**
| 模式 | 意图 | 是否走辩论 | 是否检索 KB |
|---|---|---|---|
| `analysis` | 分析类问题 | 单次调用即可 | 是 |
| `debate` | 需要多视角碰撞 | 是（完整辩论） | 视情况 |
| `writing` | 生成文档/文案 | 单次调用 | 否 |
| `code` | 编程相关 | 单次调用 | 否 |

**产出文件**
- `backend/core/intent.py` — 意图识别（轻量：提示词分类 + 规则兜底，不上分类模型）
- `backend/api/routes/tasks.py` — 按意图选择执行路径
- `backend/api/routes/conversations.py` — 意图结果落库
- `frontend/src/store/appStore.ts` — 意图结果驱动 UI
- `tests/test_intent.py`

**识别策略**
1. **规则优先**（快、免费、可解释）：关键词/正则命中直接定意图
2. **模型分类兜底**：规则不明确时用一个轻量模型调用做分类（1 次短调用）
3. **用户纠正**：前端允许手动切换意图，纠正结果记入 DB 用于后续优化

**验证命令**
```bash
pytest -q tests/test_intent.py
```

**完成标准**
- [ ] 四种模式都能被正确识别
- [ ] 识别结果落库，可统计准确率
- [ ] 规则优先、模型兜底两条路径都有测试
- [ ] 模糊输入有兜底（默认走 `debate` 或提示用户选择）
- [ ] 用户手动纠正的意图被记录，且能统计"规则命中率 vs 纠正率"
- [ ] `analysis` 模式确实会走知识库检索（与阶段 D 联通）

---

### G4 · 反思与自愈

**目标**：工具连续失败时，agent 能换方案而不是死磕。**对应 Agent 岗能力清单「反思与自愈：执行失败后自我检查、换方案重试、Human-in-the-Loop（关键步骤找人确认）」。**

**现状**：C4 的降级是"重试 1 次 → 注入工具不可用提示"。G4 补上的是**换方案**：换工具、换参数、换策略。

**三级自愈**
| 层级 | 触发 | 动作 |
|---|---|---|
| L1 重试 | 单次工具失败 | 指数退避重试（C4 已有） |
| L2 换方案 | 同工具连续失败 ≥2 次 | 换工具（`web_search` → `internal_kb.search`）或换参数（简化 query） |
| L3 换策略 | 全部工具都失败 | 注入反思提示让模型自己判断"无可用工具，基于现有信息作答并标注未核实" |

**Human-in-the-loop 复用**：已有的 `interrupt` 通道（`WAITING_USER` 状态）扩展为支持 `REQUEST_TOOL_PERMISSION` 动作——需要用户确认的工具走这个通道（与 C6 的 `mutating` 级别对应）。

**产出文件**
- `backend/core/self_heal.py` — 自愈策略
- `backend/core/agent_loop.py` — 接入自愈
- `backend/utils/state_enum.py` — `InterventionAction` 追加 `REQUEST_TOOL_PERMISSION`
- `backend/api/routes/tasks.py` — 处理新的干预动作
- `frontend/src/components/chat/InterventionButtons.tsx` — 新按钮
- `tests/test_self_heal.py`

**验证命令**
```bash
pytest -q tests/test_self_heal.py
pytest -q tests/test_debate_schedule.py   # 回归：干预流程没被破坏
```

**完成标准**
- [ ] L1/L2/L3 三级自愈都有测试
- [ ] L2 换方案后，工具调用记录里能看到"尝试 A 失败 → 尝试 B 成功"
- [ ] L3 时模型明确声明"基于现有信息作答，未能核实"
- [ ] `REQUEST_TOOL_PERMISSION` 干预动作能走通（用户点确认后继续）
- [ ] 自愈次数与成功率被统计（进 trace 与阶段 F 报告）
- [ ] 原有 `test_debate_schedule.py` 的干预测试仍全绿

---

## 九、阶段 H：收尾

---

### H1 · README 与架构文档

**产出文件**
- `README.md` — 重写：项目定位、功能、技术架构、**效果数据**（引用 `reports/`）、快速开始、演示视频链接
- `docs/ARCHITECTURE.md` — 架构图、模块职责、关键设计决策与取舍
- `docs/FAQ.md` — 预判的面试追问与回答要点

**完成标准**
- [ ] README 含真实效果数字，数字来源可追溯到 `reports/`
- [ ] 架构图反映最终的模块结构
- [ ] `docs/FAQ.md` 覆盖 ≥15 个高频追问

**验证命令**
```bash
# README 里的效果数字必须能追溯到 reports/ 下的真实文件
python -c "
import json, pathlib, re
readme = pathlib.Path('README.md').read_text(encoding='utf-8')
report = json.load(open('reports/final_report.json', encoding='utf-8'))
# README 中出现的百分数字面量，必须在报告里有对应来源
assert report, 'reports/final_report.json 为空'
print('README 数字来源检查通过')
"
# 架构图与实际目录结构一致（人工核对 + 目录树对比）
python -c "
import pathlib
root = pathlib.Path('backend')
assert (root / 'core').exists(), 'backend/core 不存在，架构图可能过时'
assert (root / 'rag').exists(), 'backend/rag 不存在，架构图可能过时'
print('目录结构 OK')
"
```

---

### H2 · 演示脚本与录屏

**产出文件**
- `docs/DEMO_SCRIPT.md` — 逐镜头脚本
- `demo/` 目录 — 录屏文件

**演示脚本结构（总长约 3 分钟）**
1. **0:00-0:20** 场景与动机：多模型辩论做事实核查的价值
2. **0:20-0:50** Agent 循环：展示工具调用轨迹面板（**核心亮点**）
3. **0:50-1:20** 内部知识库：检索 + 段落级跳转
4. **1:20-2:00** 冲突裁决：展示【信息冲突】标注与权威级裁决
5. **2:00-2:30** 评估报告：展示三项指标与基线对比
6. **2:30-3:00** 工程规范：CI、测试、架构

**完成标准**
- [ ] 脚本逐镜头写好（含要说的话）
- [ ] 录屏完成，时长 ≤3 分钟
- [ ] 录屏中无 API key、无敏感信息
- [ ] 录屏画面清晰，能看清工具调用面板与冲突标注

**验证命令**
```bash
# 1. 录屏文件存在且时长合规
python -c "
import pathlib
files = list(pathlib.Path('demo').glob('*.mp4'))
assert files, 'demo/ 下没有录屏文件'
print('录屏:', [f.name for f in files])
"
# 2. 脚本覆盖 6 个镜头
python -c "
import pathlib, re
s = pathlib.Path('docs/DEMO_SCRIPT.md').read_text(encoding='utf-8')
shots = re.findall(r'^\d+\.\s+\*\*\d+:\d+-\d+:\d+', s, re.M)
assert len(shots) >= 6, f'镜头数 {len(shots)} < 6'
print('镜头数:', len(shots))
"
# 3. 录屏里不能出现 key（用 ffprobe 抽帧 + OCR 太重，改为人工过目后在此勾选）
#    手动确认：scrub 视频中的 API key 与敏感信息
```

---

### H3 · 性能与鲁棒性

**目标**：有性能数字，且在异常情况下不崩。

**产出文件**
- `scripts/benchmark.py` — 基准测试
- `reports/performance.json` — 性能数据
- `docs/PERFORMANCE.md`

**测量项**
- 单次发言端到端延迟（P50 / P95）
- 工具调用额外延迟
- 并发工具调用 vs 串行的耗时对比
- 长辩论（多轮多模型）的上下文增长
- 鲁棒性场景回归（模型 API 全挂、工具全超时、超长上下文）

**完成标准**
- [ ] 有 P50 / P95 数字
- [ ] 有并发 vs 串行的对比数据（**呼应阶段 C5**）
- [ ] 模型 API 全挂时，辩论仍给出可读的错误提示而非白屏
- [ ] 超长上下文不会炸（有截断或压缩策略）
- [ ] 鲁棒性场景有回归用例覆盖（可重复执行，不是手工验一次）
- [ ] `reports/performance.json` 里的鲁棒性场景数 ≥3

> **工具调用准确率 / 参数正确率不在本节点统计**——那两项在 **C6** 收口（参数白名单校验结果已入 trace）。本节点只需在 `reports/performance.json` 里**引用** C6 的统计结果，不要重复计算。

**验证命令**
```bash
# 基准脚本可重复执行，结果结构完整
python scripts/benchmark.py --output reports/performance.json
python -c "
import json
d = json.load(open('reports/performance.json', encoding='utf-8'))
assert 'latency' in d, '缺 latency'
assert 'robustness' in d, '缺 robustness'
print('性能报告结构 OK')
"
# 鲁棒性场景全部通过（不崩、可读提示）
pytest -q tests/test_robustness.py
```

---

### H4 · 求职材料打包

**产出文件**
- `docs/RESUME_DRAFT.md` — 简历条目草稿（3 种长度：1 行 / 3 行 / 5 行）
- `docs/INTERVIEW_PREP.md` — 深挖准备

**简历要点（基于最终实现如实写）**
- 装备自研 MCP 聚合 server 的 multi-agent 辩论系统
- Agent 自主并发调用工具实时事实核查，三层终止条件 + 错误降级 + 自然收敛兜底
- 轻量本地向量库 + 来源权威级冲突裁决（内部规范 > 官方文档 > 公开网络）
- 段落级引用溯源（字符偏移）
- 异源多 judge 评估体系，幻觉检出率从 **X%** 提升到 **Y%**（X/Y 来自 `reports/final_report.json`）

**必须做到的诚实性要求**
- [ ] **模拟企业文档是自写的虚构内容**，简历或面试中主动说明，不让面试官来问
- [ ] 效果数字全部来自 `reports/`，注明口径与评估集版本
- [ ] 不写"数据完全不出内网"（联网搜索 + 外部模型 API 都会出网），写"内部知识库内容与向量索引不出本机"
- [ ] 检索/标注率若未达标，如实写出并说明原因
- [ ] **不把它包装成"多 Agent 系统"**——是多模型角色分工 + 单 agent 工具调用循环
- [ ] 若最终没做 Plan-and-Execute，如实说是 ReAct 循环
- [ ] **不写"从未泄漏过密钥"**——A0 处理的是已泄漏 key 的轮换；正确表述是"发现并处置了密钥泄漏问题"（这反而是加分项）

**完成标准**
- [ ] 三种长度的简历条目
- [ ] `docs/INTERVIEW_PREP.md` 覆盖 ≥20 个深挖问题，每个有 3-5 句可背诵的回答
- [ ] 所有主张能追溯到代码或 `reports/` 文件

**验证命令**
```bash
# 简历里的每个数字都必须能在 reports/ 里找到
python -c "
import json, pathlib, re
resume = pathlib.Path('docs/RESUME_DRAFT.md').read_text(encoding='utf-8')
report = json.load(open('reports/final_report.json', encoding='utf-8'))
nums = re.findall(r'(\d+(?:\.\d+)?)\s*%', resume)
assert nums, '简历里没有任何百分比'
for n in nums:
    assert any(abs(float(n) - v) < 0.01 for v in report.get('all_values', [])), \
        f'简历里的 {n}% 在 reports/final_report.json 里找不到对应值'
print('简历数字全部可追溯')
"
# 深挖问题数量
python -c "
import pathlib, re
s = pathlib.Path('docs/INTERVIEW_PREP.md').read_text(encoding='utf-8')
qs = re.findall(r'^###\s+\d+\.', s, re.M)
assert len(qs) >= 20, f'深挖问题 {len(qs)} < 20'
print('深挖问题数:', len(qs))
"
# 敏感信息扫描
grep -rn "sk-[a-f0-9]\{32,\}" docs/RESUME_DRAFT.md docs/INTERVIEW_PREP.md
# 预期：无输出
```

---

## 十、附录

### 10.1 全局回退策略速查

| 触发条件 | 应对 |
|---|---|
| ~~**旧 key 仍在中转站有效**~~ | ~~A0 未完成 → 立即作废~~ ✅ 已处置（2026-11-25 实测 401） |
| 评估集区分度过低（全 5 分） | 增加难度梯度或换 judge 模型族 |
| 幻觉检出提升 < 5% | 回 B1 检查评估集区分度 |
| 工具调用假阳性高 | 强化提示词"无证据不调工具" |
| 工具超时频发 | 加超时阈值（默认 10s）+ 熔断（连续 3 次超时本轮禁用该工具） |
| recall@5 < 60% | 换 `bge-base-zh-v1.5` → 加标题感知切块 → 接受 demo 水平并标注 |
| 冲突标注率 < 90% | 强化提示词 + few-shot → 回 D5 修引用格式 → 接受并记录实际值 |
| Fleiss' kappa < 0.6 | 减至 2 judge → 换 prompt → 接受现实并如实记录 |
| MCP SDK API 变动 | 查当前稳定版文档，不照抄伪代码 |
| 混合+重排 recall 低于纯向量 | 调融合权重 → 仍不行则保留纯向量为默认、重排作为可选开关，如实记录负结果 |

### 10.2 明确不做的事

这些是**主动的取舍**，不是遗漏。面试时要能讲清楚理由，附在 10.9 面试防线里。

| 不做 | 理由 |
|---|---|
| **LangGraph 重构** | 不替换手写 asyncio 循环。现有循环可控、可测、依赖少。状态显式、调度逻辑清晰，避免框架抽象泄漏。若团队已有 LangGraph 资产再迁移 |
| **自研 MCP Host** | 用 MCP Python SDK 现成 `ClientSession`。工业界多数团队的共识是"能用标准协议就别自己造" |
| **重型 RAG 基建** | 不上 sqlite-vec / bge-m3 部署 / 结构感知切块调参。chromadb 嵌入式够用，真实企业落地再升级到 Qdrant + bge-m3 |
| **Wikipedia/arXiv 作为内部文档** | 自写模拟企业文档替代，保证"内部规范 vs 外部信息"冲突场景真实可信 |
| **多 judge 对齐前置到评估基线阶段** | 放到完整评估阶段（阶段 F）末尾做。阶段 B 只有单 judge 基线，没有足够可评发言时做多 judge 对齐没有意义 |
| **模型微调（LoRA/SFT/DPO）** | 求职加分项但非核心，与本项目主题（agent 编排 + 评估）关联弱 |
| **真正的多 Agent 通信（A2A）** | 现有 N×M 是多模型角色分工，不是 agent 间通信。硬做成本高且易露馅，如实说是"单 agent 工具调用循环" |
| **Plan-and-Execute 独立规划阶段** | 本项目是 ReAct 循环。硬凑 plan 节点与辩论场景不匹配，如实说 ReAct |
| **rewrite git 历史抹除旧 key** | 需 force push 且会毁掉 commit 叙事（git log 本身就是简历素材）。**唯一可靠的补救是轮换密钥本身**（见 A0）。同时 A5 会确保密钥不再明文落盘，从源头断掉再次泄漏的可能 |

### 10.3 面试官风险清单（改造验收清单）

| 追问 | 现状 | 改造后 | 对应节点 |
|---|---|---|---|
| agent 怎么决定下一步动作？ | 写死轮次 | tool-use 循环，模型自主决策 | C3 |
| 工具报错/结果太大怎么办？ | 无工具 | 重试 + 截断 + 降级注入 + 自然收敛兜底 | C4, G4 |
| 内外部数据冲突怎么裁决？ | 无 | 来源权威级 + 显式标注 + 格式校验 ⭐ | E1-E3 |
| 数据安全怎么保证？ | 无 | 本地 embedding + 嵌入式向量库 + 全链路本地化清单 ⭐ | A0, A5, A7, D3 |
| 如何证明幻觉抓取能力？ | 无数字 | 幻觉检出率基线 + 提升数据（异源模型族防污染）⭐ | B1-B4, F1-F3 |
| LLM-as-judge 本身不可靠怎么办？ | 无 | 多 judge 投票 + 人工小样本对齐 | F1, F2 |
| 怎么知道改动是变好还是变坏？ | 无 | 回归基线 | B4, F3 |
| 检索质量如何度量？ | 无 | recall@5 量化 | D4, D6 |
| 模型调用了危险工具怎么办？ | 无 | 三级权限 + 参数白名单 + 审计日志 | C6 |
| 怎么知道 agent 当时在想什么？ | 无 | 决策轨迹落库可回放 | C7 |
| 长对话怎么不爆上下文？ | 无 | token 预算 + 自动压缩 | A6, G1 |
| 后端重启辩论会丢吗？ | 会 | checkpoint 断点续跑 | G2 |
| 跑一次辩论多少钱？ | 无 | token 计量 + 计价表 | A6, H3 |

⭐ 标注的是简历差异化最强的两项。

### 10.4 简历故事线

**一句话**：一个装备 MCP 自研聚合 server 的 multi-agent 辩论系统，agent 自主并发调用联网搜索实时事实核查、全链路本地化部署、按权威级裁决内外部信息冲突、带异源多 judge 评估体系，幻觉检出率从**纯 prompt 调优的能力基线 X%** 提升到装上工具/知识库后的 Y%（X/Y 待 B4/F3 完成后回填；与"系统基线 0%"的对比被刻意回避，避免"基线 0% 提升毫无意义"的面试追问）。

**展开版（30 分钟深挖骨架）**
- **架构**：FastAPI + WebSocket 全栈；多厂商模型适配层；N×M 辩论编排
- **Agent 化**：自研 `truthseeker-tools` MCP server 聚合内外部工具；tool-use 循环（并发调用 + 三层终止 + 错误降级 + 自然收敛兜底）；辩驳 agent 自主决定联网查证或检索内部库
- **企业场景**：轻量本地向量库（chromadb + bge-small-zh-v1.5）+ 来源权威级冲突裁决（内部规范 > 官方文档 > 公开网络）+ 自写模拟企业文档作为内部知识源 + 段落级引用溯源（字符偏移）
- **质量**：B/F 阶段评估驱动迭代，**异源模型族防污染**（样本生成与 judge 不同源），幻觉检出集 + 冲突识别集 + 检索质量集，回归基线记录于 CHANGELOG
- **工程**：208+ 测试用例、ruff / eslint、GitHub Actions CI（含覆盖率）、全链路落库可回放

**深挖高频点**
- MCP 多工具并发调用：`tool_calls` 批量发起，client 端异步并行等待
- 段落级引用溯源：chromadb metadata 存 `start_char`/`end_char`，前端跳转到具体位置
- 自然收敛兜底：工具实际调用次数 ≥ 1 才算收敛，避免模型忽略工具错误假装查完
- 异源 judge 防污染：评估集生成与评分用不同模型族

### 10.5 本地化部署清单（知识库阶段的简历亮点硬约束）

"企业数据不出内网"必须在部署层兑现，**面试深挖高频点**：

| 资源 | 路径/通道 | 备注 |
|---|---|---|
| embedding 模型权重 | `models/bge-small-zh-v1.5/` | 首次启动自动从 Hugging Face 下载，下载后即离线 |
| 向量库持久化 | `data/chroma/` | 全本地文件系统 |
| 推理通道 | 本地 sentence-transformers + chromadb 嵌入式持久化 | 不调外部 API、无独立进程、不开端口 |
| 检索接口 | FastAPI 内部路由 | 不暴露公网 |
| MCP server | stdio 模式连接 client | 不开 TCP 端口 |

**原则**：除下载模型权重那一刻外，内部知识库的文档内容与向量索引不触达外网。

**⚠️ 必须诚实说明的例外**：联网搜索工具与外部模型 API **会**把辩题内容和查询词发到外部服务。因此对外表述应为"**内部知识库内容与向量索引不出本机**"，而非"数据完全不出内网"。这一点在 A5 的 `docs/SECURITY.md` 与 H4 的简历草稿里都要写清楚。

### 10.6 文件布局（最终态）

```
TruthSeeker/
├── backend/
│   ├── main.py
│   ├── api/routes/           # tasks, models, conversations, prompts, stream_helper
│   ├── core/                 # prompt_engine, models, agent_state, agent_loop,
│   │                         # tool_registry, tool_spec, tool_security, mcp_client,
│   │                         # trace, context_manager, checkpoint_manager,
│   │                         # self_heal, intent, tokens, pricing, config, errors
│   ├── db/database.py
│   ├── eval/                 # schema, dataset, judge, report, multi_judge,
│   │                         # agreement, retrieval_eval
│   ├── rag/                  # chunking, ingest, embedder, vector_store,
│   │                         # retriever, hybrid_retriever, reranker, citation
│   └── utils/state_enum.py
├── mcp-servers/
│   └── truthseeker-tools/    # 自研聚合 MCP server
├── frontend/src/
├── data/
│   ├── internal-docs/        # 10 篇模拟企业文档
│   ├── eval/                 # 评估集
│   └── chroma/               # 向量库（gitignore）
├── config/
├── scripts/
├── tests/
├── docs/
├── reports/
├── Dockerfile
├── docker-compose.yml
└── CHANGELOG.md
```

### 10.7 Agent 岗能力对照表

本表用于自查：每个能力点对应到具体节点，确保没有遗漏。表头「能力清单章节」指 Agent 岗能力清单的七大部分。

本表用于自查：每个能力点对应到具体节点，确保没有遗漏。

| 能力清单章节 | 能力点 | 对应节点 | 覆盖状态 |
|---|---|---|---|
| 一、大模型基础 | Token / 上下文窗口 | A6, G1 | ✅ |
| 一 | Temperature / 流式输出 | 已有（`debate_defaults.py`） | ✅ 已有 |
| 一 | 幻觉成因 | B2, C3 | ✅ |
| 一 | Prompt 工程 / 结构化输出 | E1, E2 | ✅ |
| 一 | Few-shot / CoT | E2 | ✅ |
| 一 | 上下文工程 | G1 | ✅ |
| 二、工具调用 | Function Calling / Tool Use | C1, C3 | ✅ |
| 二 | MCP 协议 | C1 | ✅ |
| 二 | 工具安全（权限/白名单/确认） | **C6** | ✅ 新增 |
| 三、任务规划 | ReAct 循环 | C3 | ✅ |
| 三 | Plan-and-Execute | C3（模型自主决定工具序列） | ⚠️ 部分 |
| 三 | 状态管理 / checkpoint | **G2** | ✅ 新增 |
| 三 | 短期记忆 / 上下文裁剪 | G1 | ✅ |
| 三 | 长期记忆 / 按需召回 | D3, D4 | ✅ |
| 三 | 反思与自愈 | **G4** | ✅ 新增 |
| 三 | Human-in-the-Loop | 已有 + C6, G4 | ✅ |
| 三 | 多 Agent 协同 | 现有 N×M 编排 | ⚠️ 已有，非真多 Agent |
| 四、RAG | 文档处理 / 清洗 | D2, **D6** | ✅ |
| 四 | Embedding 选型 | D3 | ✅ |
| 四 | 向量数据库 | D3 | ✅ |
| 四 | 混合检索 / 元数据过滤 / 重排 | **D6** | ✅ 新增 |
| 四 | 引用来源 / 拒答 / 防幻觉 | D5, **D6** | ✅ |
| 四 | 检索命中率评估 | D4 | ✅ |
| 五、评测 | 评测集构建 | B1, B2 | ✅ |
| 五 | LLM-as-Judge | B3, F1 | ✅ |
| 五 | 工具调用准确率 / 参数正确率 | C6（参数校验通过率入 trace） | ✅ |
| 五 | 任务成功率 / P95 / Token 成本 | A6, H3 | ✅ |
| 五 | 自愈率 | G4, F3 | ✅ |
| 五 | 决策轨迹（trace） | **C7** | ✅ 新增 |
| 六、工程 | FastAPI / RESTful / 流式 | 已有 | ✅ 已有 |
| 六 | 超时 / 重试 / 降级 | C2, C4 | ✅ |
| 六 | 框架（LangGraph 等） | 明确不做，有论述 | ✅ |
| 六 | Docker / 部署 / 日志监控 | **A7** | ✅ 新增 |
| 六 | 成本控制（多模型路由 / 缓存 / 预算） | A6, C4 | ✅ |
| 六 | 安全合规 | A0, A5, C6 | ✅ |
| 六 | 容错 | C4, G4 | ✅ |
| 七、加分项 | 模型微调 | 不做 | ❌（可选项） |
| 七 | AI Coding Agent | 不做 | ❌（可选项） |
| 七 | 前端交互 | C8, H2 | ✅ |
| 七 | 行业落地 | D, E 阶段 | ✅ |

**⚠️ 说明**：两处"部分"覆盖是有意为之——
- **Plan-and-Execute**：本项目是「模型自主决定调哪些工具」，不是「先出完整计划再执行」。要真正覆盖需要独立的 plan 节点，成本高且与辩论场景不匹配。**面试时如实说这是 ReAct 循环**。
- **多 Agent 协同**：现有 N×M 辩论是"多个模型轮流发言"，属于角色分工而非真正的 agent 间通信（A2A）。**不要把它包装成多 Agent 系统**，面试官追问 A2A 时会露馅。

### 10.8 每天的收工检查清单

```bash
# 1. 后端
pytest -q && ruff check .
# 2. 前端
cd frontend && npm run lint && npm run build
# 3. 手动冒烟
#    - 启动 uvicorn + vite
#    - 跑一场辩论，确认流式输出正常
# 4. 提交
git add -A && git commit -m "阶段X/节点Y: 描述"
# 5. 在本文件里勾掉该节点
```

### 10.9 面试话术的关键防线

以下几条是面试官最可能追问的点，**提前准备好答案**：

1. **"你的提升是从 0% 算起的吗？"** → 不是。对比的是"纯 prompt 调优的能力基线"→"装上工具/知识库后"。
2. **"内部文档是你自己写的吧？"** → 是，10 篇模拟企业文档用于构造真实冲突场景，README 已声明。
3. **"数据安全怎么保证？"** → 内部知识库内容与向量索引不出本机；但辩论内容与查询词会发送至外部模型 API（诚实）。
4. **"LLM-as-judge 本身可靠吗？"** → 3 个异源 judge + Fleiss' kappa ≥ 0.6 + 人工小样本对齐 + 样本生成与评分异源防污染。
5. **"为什么不用 LangGraph？"** → 现有循环可控可测依赖少；状态显式、调度逻辑清晰，避免框架抽象泄漏；若团队已有 LangGraph 资产再迁移。
6. **"这和 ChatDev/AutoGen 的 debate 有什么区别？"** → 它们是固定角色流水线；本项目模型自主决定调工具查证，有评估数据支撑。
7. **"工具调用失败怎么办？"** → 三级自愈：重试 → 换工具/换参数 → 换策略让模型基于现有信息作答并标注未核实。全程辩论不中断。
8. **"怎么知道改动是变好还是变坏？"** → 回归基线记录在 `reports/`，CI 跑测试，评估集版本化。
9. **"模型如果调用了删除数据的工具怎么办？"** → 三级权限模型（`read_only` / `mutating` 需确认 / `dangerous` 直接拒绝），参数白名单校验，拦截有日志审计。见 `docs/TOOL_SECURITY.md`。
10. **"你怎么知道 agent 当时在想什么？"** → 决策轨迹（trace）落库，每步的工具、参数、耗时、状态都能回放。
11. **"长对话怎么不爆上下文？"** → 每轮前做 token 预算检查，超阈值触发压缩器，摘要进 checkpoints 表。
12. **"跑一次辩论多少钱？"** → 有 token 计量与计价表，`token_usage` 表可按任务查总成本。
13. **"这是多 Agent 系统吗？"** → 是多模型角色分工协作（立论/辩驳/终审），**不是**带 A2A 通信的 agent 群。agent 能力体现在单个模型内的工具调用循环上。（诚实说明，别硬吹）
14. **"后端重启辩论会丢吗？"** → 不会。每轮存 checkpoint，支持断点续跑，从中断轮次接上。
15. **"检索不准怎么优化？"** → 混合检索（向量 + 关键词）+ 重排 + 拒答阈值，D6 有三档对比数据。

---

*文档版本：v6 · 更新于 2026-12-15*
*v6 变更：阶段 A 收官——(1) A5/A6/A7 标记 ✅ 已完成并补充实际产出与验证结果；(2) A5 采用 Fernet 加密存储（用户前端保存优先）+ 环境变量兜底，API 只回指纹；(3) A6 建立 usage 优先/估算兜底的 token 计量与可配置计价表，新增 token_usage 表与查询端点；(4) A7 单容器部署（FastAPI 托管前端静态资源）+ 命名卷持久化，静态校验通过，真实 docker build 待 Docker daemon 启动后复验；(5) 全量测试 230 → 262 passed，ruff 零告警，前端 lint/build 通过；(6) `docs/SECURITY.md` 与 `docs/DEPLOY.md` 同步更新。*
*v5 变更：A0 节点完成（2026-11-25）——(1) A0 标记 ✅ 已完成，补充实际执行结果（两个泄漏 key 实测 401、全历史扫描确认无第三处泄漏源）；(2) **移除 A0 正文中两处完整明文 key**，改用 `<OLD_KEY_FROM_GIT_HISTORY>` 占位——被 git 追踪的文档抄录已泄漏 key 属二次扩散，且会让泄漏扫描误报；(3) A0 新增"遗留项（归属 A5）"小节，明确模型 key 明文落盘问题的归属边界；(4) 1.1 节点结构图与 1.2 工时表更新 A0 状态；(5) 10.1 回退策略表首行标记为已处置；(6) 新增 `docs/SECURITY.md` 作为密钥治理与数据流向的正式文档（A0 产出文件之一）。*
*v4 变更：文档自查后修正 15 处问题——(1) 新增 **A0 密钥轮换** 阻塞节点（泄漏的 key 仍在 GitHub 远端有效，原文误把它排在 A5）；(2) A1 用例数改为 `pytest --collect-only` 实测值（原文手数函数定义，漏算 parametrize 展开）；(3) A2 明确导入风格决策（`backend/` 作为导入根，import 语句前缀不变）与跨平台命令；(4) A3 的 grep 验证改为 `test ! -d`，并补双启动方式验证；(5) A5 改为只做代码层密钥治理，密钥轮换移交 A0；(6) A6↔C4 的 token 预算依赖双向对齐（造数据在 A6、用数据在 C4）；(7) C6 补充"干预通道需从轮次间轮询升级为循环内异步等待"这一隐含前置；(8) D4 报告改名为 `recall_at_5_pure_vector.json`，避免被 D6 覆盖导致三档对比失去基线；(9) E2 明确 few-shot 示例依赖 D5 的 paragraph_id 格式；(10) D1 字数校验范围与完成标准对齐（500-1000）；(11) 10.7「工具调用准确率」从悬空的「建议 H3 补」落到 C6；(12) 10.2 / 正文中的 M1~M4b 旧编号全部替换为阶段编号；(13) 0.3 覆盖率命令补 `--cov=utils`；(14) 1.2 工时表更新为 8 节点 / 40 人日并标注 A0、A1 状态；(15) **H1~H4 补齐验证命令**——原文这 4 个节点只有完成标准没有验证命令，违反本文档 0.2「每个节点都有验证命令」的核心约束。*
*v3 变更：合并 `ROADMAP_AI_UPGRADE.md` v7 与 `补足.md`（Agent 岗能力清单），两个文件已删除。本文件成为唯一执行入口，新增：10.2 明确不做的事（含 8 项主动取舍及理由）、10.3 面试官风险清单（13 项追问→对应节点）、10.4 简历故事线、10.5 本地化部署清单（含诚实性例外说明）。原 9.x 附录编号顺延为 10.x。*
*v2 变更：对照 Agent 岗能力清单补入 A6（Token 计量）、A7（Docker）、C6（工具安全）、C7（决策轨迹）、D6（混合检索+重排+拒答）、G1-G4（上下文/断点续跑/意图识别/自愈）；原收尾阶段 G 顺延为 H。*
*v1：初始版本。*
