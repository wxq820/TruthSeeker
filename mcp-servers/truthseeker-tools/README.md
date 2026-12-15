# truthseeker-tools — 自研聚合 MCP server

阶段 C1 的骨架 server：**只定义协议边界，不接真实工具**。

## 为什么自研聚合 server

- 用 MCP 标准协议（`mcp` Python SDK，stdio 传输），不是自定义 RPC
- 把多个工具后端（搜索、知识库、后续的计算器）聚合在一个进程里，client 只连一个 server
- 与后端同栈（Python），部署简单，不开 TCP 端口，符合本地化约束

## 目录结构

```
mcp-servers/truthseeker-tools/
├── pyproject.toml               # 独立包定义
├── README.md                    # 本文档
└── truthseeker_tools/
    ├── __init__.py
    └── server.py                # FastMCP 入口，当前只注册 ping 工具
```

## 当前工具

| 工具 | 用途 | 阶段 |
|---|---|---|
| `ping` | 验证 initialize / list_tools / call_tool 全链路 | C1 |

后续阶段接入：
- `web_search` — C2（mock / wikipedia / tavily 三后端）
- `kb_search` — D 阶段（本地向量库检索）

## 启动方式

```bash
cd mcp-servers/truthseeker-tools
python -m truthseeker_tools.server
```

`backend/core/mcp_client.py` 会用 stdio 方式自动拉起它，无需手动启动。

## 与后端的关系

```
FastAPI backend
  └─ core/mcp_client.py ──stdio──> truthseeker-tools (本 server)
                                     └─ tools/...（C2 起）
```

工具描述在后端统一成 `ToolSpec`，再转换为 OpenAI `tools` 或 Anthropic `input_schema`
两种格式（见 `backend/core/tool_spec.py`）。
