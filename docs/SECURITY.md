# 安全与数据流向说明（SECURITY.md）

> 本文档是 TruthSeeker 的密钥治理与数据流向说明，是 **阶段 A / 节点 A0（密钥轮换）** 的核心产出。
> 文档中的每条结论都可复现验证，验证命令写在 §6。

**最后更新**：2026-12-15
**适用范围**：阶段 A5 完成后（A6~A7 未开始）

---

## 1. 一句话结论

**已发生的密钥泄漏已处置完毕**：两个泄漏到 GitHub 远端历史的 key 均已在中转站后台作废，实测调用返回 `HTTP 401`；当前工作区与 git 追踪的文件中不存在任何明文密钥。

**但代码层的密钥治理已完成（A5，2026-12-15）**：前端保存的 key 加密写入 `data/models.json`，环境变量可兜底，API 不回显 key。详见 §3。

---

## 2. 密钥泄漏事件记录

### 2.1 事件概要

| 项目 | 内容 |
|---|---|
| 泄漏载体 | Git 仓库公开历史（远端 `github.com/wxq820/TruthSeeker`） |
| 泄漏内容 | 2 个中转站 API key（`https://api.aijws.com`） |
| 首次泄漏提交 | `76a9d19` "Initial commit: TruthSeeker project" |
| 泄漏文件 | `data/models.json`（含明文 `api_key` 字段）、`.env` |
| 停止跟踪提交 | `d52f805` "security: 停止跟踪 .env 和 data/models.json，修正 .gitignore 密钥路径" |
| 处置日期 | 2026-11-25（轮换验证通过） |
| 当前状态 | **两个 key 均已失效（HTTP 401）** |

### 2.2 泄漏 key 清单

已被作废的两个 key（**完整值仅存在于 git 历史中，此处按前缀+sha256 摘要形式记录，避免二次扩散**）：

| # | Key 前缀 | 目标服务 | 状态 | 验证结果 |
|---|---|---|---|---|
| 1 | `sk-707e9db3ecc0e911` | `https://api.aijws.com` | 已作废 | `HTTP 401` |
| 2 | `sk-714168d7adae4178` | `https://api.aijws.com` | 已作废 | `HTTP 401` |

> **为什么这里不写完整 key**：本文档是**被 git 追踪的文件**。把已泄漏的 key 再抄一遍进来，只会多一个泄漏副本，而且明文的旧 key 会被 `git ls-files | grep` 之类的泄漏扫描误判成"新泄漏"。完整的旧 key 可用 `git show 76a9d19:data/models.json` 复现，但**任何人都不应该再使用它们**。

### 2.3 全历史扫描结论

对 `git rev-list --all` 的**每一个提交**做了 `sk-[a-f0-9]{32,}` 全量扫描，结果：**历史上总共只出现过 2 个 key**（即 §2.2 表中那两个，均已作废），没有第三处泄漏源。

复现命令：

```bash
for c in $(git rev-list --all); do git grep -h -o -E 'sk-[a-f0-9]{32,}' $c 2>/dev/null; done | sort -u
```

> 输出会包含两个已作废 key 的完整值——**这是只读复现，不要使用它们**。本文档本身刻意不抄录完整值，理由见 §2.2 的说明。

### 2.4 为什么没有 rewrite git 历史

`git filter-repo` / `filter-branch` 可以把 key 从历史里抹掉，但需要 `force push`，而：

1. **会毁掉 commit 叙事**——`git log` 本身就是这个项目的简历素材（`docs/EXECUTION_PLAN.md` §0.2 明确要求"每个节点独立 commit，commit message 用 `阶段X/节点Y: 描述`"）。重写历史会让所有 hash 变化。
2. **force push 会毁掉所有协作者的本地副本**，且 GitHub 上已 fork / clone 的副本无法收回。
3. **停止跟踪 ≠ 密钥失效，但密钥失效 ≠ 必须重写历史**。真正的补救是**让 key 本身不可用**——这一条已经做到。

> 面试话术（见 `docs/EXECUTION_PLAN.md` §10.9）：**"我们发现并处置了密钥泄漏问题"**，而不是"从未泄漏过密钥"。前者是加分项，后者经不起追问。

---

## 3. 密钥存放现状

### 3.1 当前状态（诚实描述）

| 密钥 | 存放位置 | 是否明文 | 是否被 git 追踪 | 状态 |
|---|---|---|---|---|
| 各厂商模型 key | `data/models.json` | **否（Fernet 密文）** | **否**（`.gitignore` 已排除） | ✅ A5 已治理 |
| 各厂商模型 key（可选兜底） | 前端设置页 → `POST /api/models` | 传输中明文（本地 HTTP） | 否 | 保存时加密落盘；无 TLS 是本机应用边界 |
| `.env`（模板） | `.env.example` | 仅占位符 | 是 | ✅ 安全 |
| `.env`（实际） | `.env` | 是 | 否（`.gitignore` 已排除） | ✅ 安全 |

### 3.2 `.gitignore` 的关键规则

```gitignore
.env
data/models.json
```

`git check-ignore -v .env` 与 `git check-ignore -v data/models.json` 均可验证命中。

### 3.3 A5 已生效的防护

| 防护 | 说明 |
|---|---|
| `backend/core/config.py` 统一配置入口 | 环境变量 > `.env` > 默认值；代码/JSON 不含真实 key |
| `backend/core/crypto_storage.py` 加密落盘 | 用户在前端保存的 key 用 Fernet 加密后写入 `data/models.json`（`enc:` 前缀），主密钥在 `data/.secret.key`（权限 0600） |
| API 响应不回显 key | `ModelResponse` 不含 `api_key`，只返回 `api_key_configured` 与 `sha256` 指纹 |
| 调用时动态解析 | `_call_model` / `_stream_model` 优先读加密保存的 key，其次按厂商读环境变量；自定义中转站可指定 `api_key_env` |
| 密钥不写日志 | 所有日志只记录 vendor / base_url / 模型名 |

### 3.4 A5 已解决的遗留项（2026-12-15）

- [x] 模型 `api_key` 不再明文落盘——Fernet 加密后写入 `data/models.json`
- [x] 统一配置入口 `backend/core/config.py`（env > `.env` > 默认值）
- [x] `.env` 加载机制（`python-dotenv`，缺失时优雅降级为只读进程环境变量）
- [ ] 前端提交 key 无 TLS——本机单机应用的固有边界，部署文档如实说明（A7）

**威胁模型边界**：加密保护的是"配置文件被拷走 / 误提交 git / 磁盘 grep"场景；若攻击者已控制本机并同时拿到 `data/.secret.key`，则无法防护——这不是本地单机应用能承诺的。

---

## 4. 数据流向

### 4.1 完整数据流图

```
┌──────────────────────── 本机 ────────────────────────┐
│                                                      │
│  浏览器 (前端)                                       │
│    │  POST /api/models  {api_key 明文}               │
│    ▼                                                  │
│  FastAPI 后端 (localhost:8000)                       │
│    │                                                 │
│    ├─► data/models.json   模型配置(api_key 加密) ✅
│    │                                                 │
│    ├─► db/history.db      SQLite：任务、发言、对话    │
│    │                                                 │
│    └─► 发起外部 HTTPS 请求 ────────────────────┐     │
│                                               │     │
└───────────────────────────────────────────────┼─────┘
                                                │
                    ╔═══════════════════════════▼══════════════╗
                    ║  外部服务（会离开本机）                    ║
                    ║                                          ║
                    ║  ① 模型 API（OpenAI / Anthropic /        ║
                    ║     Dashscope / Volcengine / DeepSeek /  ║
                    ║     Groq / 自定义中转站）                ║
                    ║     发送：辩题、角色提示词、历史发言      ║
                    ║                                          ║
                    ║  ② 联网搜索（阶段 C2 才引入）            ║
                    ║     发送：查询词                          ║
                    ║                                          ║
                    ║  ③ embedding 模型下载（阶段 D3 才引入）  ║
                    ║     发送：仅模型权重请求，无业务数据      ║
                    ╚══════════════════════════════════════════╝
```

### 4.2 哪些数据不出本机

| 数据 | 是否出本机 | 说明 |
|---|---|---|
| `db/history.db`（任务/发言/对话记录） | ❌ **不出** | 仅本地 SQLite 文件 |
| `data/models.json`（模型配置） | ❌ **不出** | 仅本地文件，key 为密文 |
| 内部知识库文档内容（阶段 D） | ❌ **不出** | 摄入与向量索引均在本机 |
| 向量索引（阶段 D） | ❌ **不出** | `data/chroma/`，本地文件系统 |
| **辩题内容** | ✅ **会出** | 发给外部模型 API |
| **角色提示词 + 历史发言** | ✅ **会出** | 发给外部模型 API |
| **搜索查询词**（阶段 C2） | ✅ **会出** | 发给搜索后端 |

### 4.3 诚实的对外表述

✅ **正确表述**：
> "内部知识库内容与向量索引不出本机。"

❌ **错误表述**：
> "数据完全不出内网。"

原因：联网搜索工具与外部模型 API **必然**会把辩题内容和查询词发到外部服务。声称"完全不出内网"在面试现场被追问一句"那模型调用呢"就会露馅。

> 该诚实性要求同样约束 `docs/RESUME_DRAFT.md`（节点 H4）。

---

## 5. 密钥轮换操作手册（可复现）

### 5.1 轮换步骤

1. 登录中转站后台 → **作废（revoke）** 旧 key
2. 生成新 key
3. **只写进本地 `.env`**（可选兜底）或前端设置页——前端保存的 key 由 A5 加密写入 `data/models.json`，不写进任何被 git 追踪的文件
4. 验证旧 key 确实失效（返回 401）

### 5.2 验证旧 key 失效

```bash
# Git Bash / WSL
curl -s -o /dev/null -w "%{http_code}" https://api.aijws.com/v1/chat/completions \
  -H "Authorization: Bearer <OLD_KEY>" \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o","messages":[{"role":"user","content":"hi"}],"max_tokens":1}'
# 预期：401
```

```powershell
# PowerShell（注意：PowerShell 的 curl 是 Invoke-WebRequest 的别名，必须用 curl.exe）
curl.exe -s -o NUL -w "%{http_code}" https://api.aijws.com/v1/chat/completions `
  -H "Authorization: Bearer <OLD_KEY>" `
  -H "Content-Type: application/json" `
  -d '{"model":"gpt-4o","messages":[{"role":"user","content":"hi"}],"max_tokens":1}'
# 预期：401
```

### 5.3 轮换后的例行动作

| 动作 | 频率 | 原因 |
|---|---|---|
| 检查 git 追踪文件无明文 key | 每次 commit 前 | 防回归 |
| 轮换生产用 key | 每 90 天 | 降低窗口期风险 |
| 检查依赖的 CVE | 每月 | 供应链风险 |

---

## 6. 验证命令（节点 A0 的可执行验收）

### 6.1 旧 key 必须失效

见 §5.2。实测结果：**两个 key 均返回 401**（2026-11-25）。

### 6.2 当前工作区没有明文 key 被追踪

```bash
# Git Bash / WSL
git ls-files | xargs grep -l "sk-[a-f0-9]\{32,\}" 2>/dev/null
# 预期：无输出
```

```powershell
# PowerShell
git ls-files | ForEach-Object { if (Test-Path $_ -PathType Leaf) { Select-String -Path $_ -Pattern 'sk-[a-f0-9]{32,}' -ErrorAction SilentlyContinue } }
# 预期：无输出（docs/SECURITY.md 与 docs/EXECUTION_PLAN.md 已改为不写完整 key）
```

### 6.3 `.env` 未被追踪

```bash
git check-ignore -v .env
# 预期：.gitignore:49:.env    .env
```

### 6.4 全历史 key 扫描

```bash
for c in $(git rev-list --all); do git grep -h -o -E 'sk-[a-f0-9]{32,}' $c 2>/dev/null; done | sort -u
# 预期：仅输出已作废的 2 个旧 key
```

---

## 7. 相关节点

| 节点 | 职责 | 状态 |
|---|---|---|
| **A0** | 密钥轮换（作废泄漏 key）+ 本文档 | ✅ 已完成 |
| A5 | 代码层密钥治理：`backend/core/config.py`、加密存储、key 不落明文 | ✅ 已完成（2026-12-15） |
| A7 | Docker 部署：key 通过环境变量注入，不写进镜像 | ⬜ 待办 |
| C6 | 工具安全：权限分级、参数白名单、审计日志 | ⬜ 待办 |

---

*文档版本：v1 · 生成于 2026-11-25 · 对应节点 A0*
