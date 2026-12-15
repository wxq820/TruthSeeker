# truthseeker-tools — 自研聚合 MCP server

用 MCP 标准协议（`mcp` Python SDK，stdio 传输）实现的聚合工具 server。
C1 搭建骨架，C2 接入第一个真实工具 `web_search`。

## 为什么自研聚合 server

- 用 MCP 标准协议，不是自定义 RPC
- 把多个工具后端（搜索、知识库、后续的计算器）聚合在一个进程里，client 只连一个 server
- 与后端同栈（Python），部署简单，不开 TCP 端口，符合本地化约束

## 目录结构

```
mcp-servers/truthseeker-tools/
├── pyproject.toml                  # 独立包定义
├── README.md                       # 本文档
└── truthseeker_tools/
    ├── __init__.py
    ├── server.py                   # MCP 低层 Server 入口 + 工具分发
    └── tools/
        ├── search.py               # 统一返回结构 SearchResult
        ├── registry.py             # 按 SEARCH_BACKEND 选择后端
        └── backends/
            ├── mock.py             # 固定数据集（CI 离线）
            ├── wikipedia.py        # Wikipedia opensearch（免 key）
            └── tavily.py           # Tavily API（需 TAVILY_API_KEY）
```

## 当前工具

| 工具 | 用途 | 阶段 |
|---|---|---|
| `ping` | 验证 initialize / list_tools / call_tool 全链路 | C1 |
| `web_search` | 可插拔联网搜索，返回 `{title, url, snippet, source_type}` | C2 |

后续阶段接入：`kb_search`（D 阶段，本地向量库检索）。

## 搜索后端切换

通过环境变量 `SEARCH_BACKEND` 选择（默认 `mock`）：

```bash
SEARCH_BACKEND=mock       # 固定数据集，CI 离线可跑
SEARCH_BACKEND=wikipedia  # zh.wikipedia.org opensearch，免 key，默认 10s 超时
SEARCH_BACKEND=tavily     # 需填 TAVILY_API_KEY，缺 key 时抛清晰错误
```

统一返回结构：

```json
{"title": "...", "url": "...", "snippet": "...", "source_type": "wikipedia"}
```

真实调用记录见 [`docs/SEARCH_BACKENDS.md`](../../docs/SEARCH_BACKENDS.md)。

## 启动方式

```bash
cd mcp-servers/truthseeker-tools
python -m truthseeker_tools.server
```

`backend/core/mcp_client.py` 会用 stdio 方式自动拉起它，无需手动启动。

> Windows 注意：`mcp==0.9.1` 的 stdio 传输用严格 UTF-8 解码子进程 stdout，
> 在部分 Windows 环境会解码失败。CI 用内存 mock session 验证协议链路；
> 真实 stdio 调用需在类 Unix 环境或确认编码后使用。

## 与后端的关系

```
FastAPI backend
  └─ core/mcp_client.py ──stdio──> truthseeker-tools (本 server)
                                     ├─ ping
                                     └─ web_search ──> tools/registry.py
                                                         ├─ mock
                                                         ├─ wikipedia
                                                         └─ tavily
```

工具描述在后端统一成 `ToolSpec`，再转换为 OpenAI `tools` 或 Anthropic `input_schema`
两种格式（见 `backend/core/tool_spec.py`）。
