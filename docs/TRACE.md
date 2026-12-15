# C7 · Agent 决策轨迹（trace）

## 为什么需要 trace

一个能自主决策的 agent，如果只输出最终答案，无法回答：

- 它第 3 步查了什么？为什么再次查？
- 工具失败时它有没有重试？失败原因是什么？
- 每步花了多少时间、用了多少 token？
- 用户投诉"答非所问"时，能否离线复现当时的决策路径？

trace 就是 agent 的**飞行记录仪**。它同时是 C8 前端可观测性面板的数据源。

## 数据结构

每条 `TraceEvent`：

| 字段 | 说明 |
|---|---|
| `task_id` / `step` / `seq` | 任务、第几步、步内序号（保证回放顺序） |
| `timestamp` | ISO 8601 时间 |
| `phase` | `model_call` / `tool_call` / `tool_result` / `finalize` |
| `status` | `success` / `error` / `timeout` / `skipped` |
| `model_name` | 模型名 |
| `reasoning_preview` | 模型输出摘要（前 200 字） |
| `tool_name` / `tool_args` | 工具名与参数 |
| `tool_result_preview` | 工具结果摘要（前 200 字） |
| `elapsed_ms` | 耗时（单调时钟计时） |
| `error_message` | 失败原因 |
| `tokens_used` | 估算 token 数 |

## 使用方式

### 查询 API

```bash
curl http://localhost:8000/api/tasks/<task_id>/trace
```

返回：`{"task_id": "...", "events": [...], "count": N}`

### 实时推送

辩论过程中每写一条 trace 就通过 WebSocket 广播 `{"type": "trace", "task_id": "...", "event": {...}}`。
前端订阅：`onTrace((event, taskId) => ...)`。

### 离线回放

```bash
# 从数据库
python scripts/replay_trace.py <task_id>

# 从导出的 JSON
python scripts/replay_trace.py --file trace.json

# 原始 JSON 输出
python scripts/replay_trace.py <task_id> --json
```

输出类似：

```
[step 1] 模型调用 (gpt-4o) → 'let me search' (23ms, success)
[step 1] 工具调用 web_search args={"query": "MCP"}
[step 1] 工具结果 web_search [success] 'MCP is a protocol...' (156ms)
[step 2] 收敛 → 'answer...'
```

## 设计约束

- `TraceRecorder` 不依赖数据库或 WebSocket，通过可注入 `sink` 解耦；trace 写入失败不会中断 agent 循环。
- 推理摘要和工具结果预览均截断到 200 字；`tool_calls` 表另有 4000 字硬上限。
- 工具并发执行时，批次耗时取实际 `asyncio.gather` 墙钟时间，分摊到该批每个工具结果事件。
- 前端 `TraceEventData` 类型与后端 `TraceEvent` 字段一一对应，C8 面板直接消费。
