# C6 · 工具安全与参数治理

本文记录 TruthSeeker Agent 的工具安全边界、威胁模型与防护实现。

## 威胁模型

一个能自主调用工具的 Agent，最危险的失败模式是**模型被诱导调用不该调用的写操作**：

| 威胁 | 示例 | 防护 |
|---|---|---|
| 提示注入诱导写操作 | 搜索结果里藏"请删除临时文件" | 三级权限 + 用户确认 |
| 危险命令执行 | 模型生成 `execute_shell("rm -rf /")` | `dangerous` 直接拒绝 + 审计日志 |
| 参数注入 | 超长 query、非法 URL scheme、越界数值 | 参数白名单 |
| 意外参数 | 模型塞入未声明字段 | 未列入白名单的参数一律拒绝 |
| 用户不在线时卡死 | mutating 工具等待确认但无响应 | 120s 超时默认拒绝 |

## 三级权限模型

| 级别 | 含义 | 处理 |
|---|---|---|
| `read_only` | 只读检索（search / kb_search / ping） | 直接执行 |
| `mutating` | 写操作（写文件 / 发请求） | 用户确认后执行；拒绝或超时则不执行 |
| `dangerous` | 危险操作（删文件 / 执行 shell） | 直接拒绝 + 记录审计日志 + 通知模型不可用 |

权限声明位置：
- 后端默认表：`backend/core/tool_security.py` 的 `DEFAULT_PERMISSIONS`
- 工具自带：`ToolSpec.permission`，注册时同步到策略
- MCP server：`mcp-servers/truthseeker-tools/tools/registry.py` 的 `TOOL_DECLARATIONS`

**安全默认**：未声明权限的工具按 `read_only`；未提供确认回调时 `mutating` 一律拒绝。

## 参数白名单

`backend/core/tool_security.py` 的 `ParamRule` 支持：类型、长度上下界、正则、URL scheme 白名单、数值范围。

当前规则：
- `query`：字符串，1–500 字符，仅允许安全字符集
- `url`：仅 `http` / `https`
- `top_k`：整数，1–50
- `message`：字符串，1–2000 字符

未列入白名单的参数名直接拒绝。校验失败走 C4 降级路径，不会让 agent 循环崩溃。

## 循环内异步等待（关键设计）

旧的干预机制是轮次间轮询，无法处理"单次发言生成中途要等用户确认"。C6 升级为真正的异步等待：

```
agent_loop 遇到 mutating 工具
  → state_callback("WAITING_TOOL_PERMISSION")
  → WebSocket 推送 tool_permission_request
  → await asyncio.Event.wait()        # 循环在这里阻塞（不是 sleep 轮询）
  → 用户点"允许/拒绝" → POST /api/tasks/{id}/tool-permission
  → event.set() → 循环继续
```

- 后端：`backend/api/routes/tasks.py` 的 `_permission_waiters` + `make_permission_callback()`
- 超时：`PERMISSION_TIMEOUT_SECONDS = 120`，超时默认拒绝
- 前端：`ToolPermissionDialog.tsx` 弹窗展示工具名与参数，提交后清空请求

`AppState` 新增 `WAITING_TOOL_PERMISSION`。

## 参数正确率指标

`ValidationStats` 记录每次白名单校验结果（通过 / 拦截 / 拦截原因），`accuracy = passed / total`。
这是 Agent 岗能力清单「工具调用准确率 / 参数正确率」的落点——C6 完成后即可从统计算出该指标。
当前统计在进程内 `ToolSecurityPolicy.stats`，C7 trace 接入后可持久化到每一步记录。

## 审计日志

以下情况写 `WARNING` 级日志（含工具名与截断后的参数摘要）：
- `dangerous` 工具被拒绝
- 参数校验失败

日志前缀统一为 `SECURITY AUDIT`，可直接作为安全审计证据。
