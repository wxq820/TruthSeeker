"""
TruthSeeker 聚合 MCP server（C2 起接入真实工具）。

以 stdio 模式运行，用 mcp==0.9.1 的低层 Server API 暴露工具列表：
  - ping       连通性测试（C1）
  - web_search 可插拔搜索（mock / wikipedia / tavily，C2）
"""

import json
import logging

import anyio
from mcp.server import NotificationOptions, Server
from mcp.server.models import InitializationOptions
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from truthseeker_tools.tools.registry import create_search_registry
from truthseeker_tools.tools.search import SearchError

logger = logging.getLogger("truthseeker_tools.server")

server = Server("truthseeker-tools")


@server.list_tools()
async def handle_list_tools() -> list[Tool]:
    """列出本 server 提供的工具。"""
    return [
        Tool(
            name="ping",
            description="连通性测试工具：原样返回传入的消息。",
            inputSchema={
                "type": "object",
                "properties": {
                    "message": {"type": "string", "description": "要回显的消息"}
                },
                "required": ["message"],
            },
        ),
        Tool(
            name="web_search",
            description=(
                "[permission: read_only] 联网搜索工具，返回标题/链接/摘要。"
                "后端由 SEARCH_BACKEND 环境变量选择："
                "mock（离线）、wikipedia（免 key）、tavily（需 TAVILY_API_KEY）。"
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "搜索查询词"},
                    "top_k": {
                        "type": "integer",
                        "description": "返回结果条数，默认 5",
                        "default": 5,
                    },
                },
                "required": ["query"],
            },
        ),
    ]


@server.call_tool()
async def handle_call_tool(name: str, arguments: dict | None) -> list[TextContent]:
    """分发工具调用。"""
    args = arguments or {}
    if name == "ping":
        return [TextContent(type="text", text=f"pong: {args.get('message', '')}")]

    if name == "web_search":
        query = args.get("query", "")
        if not query:
            return [TextContent(type="text", text="Error: query is required")]
        top_k = int(args.get("top_k", 5))
        # registry 在每次调用时创建：让测试/运行时切换 SEARCH_BACKEND 生效
        registry = create_search_registry()
        try:
            # 搜索是同步 IO，放到线程里避免阻塞 MCP 事件循环
            results = await anyio.to_thread.run_sync(registry.search, query, top_k)
        except SearchError as exc:
            logger.warning("web_search failed: %s", exc)
            return [TextContent(type="text", text=f"Error: {exc}")]
        except Exception as exc:  # noqa: BLE001 - 工具失败需降级
            logger.warning("web_search unexpected error: %s", exc)
            return [TextContent(type="text", text=f"Error: search failed: {exc}")]
        return [TextContent(type="text", text=json.dumps(results, ensure_ascii=False))]

    return [TextContent(type="text", text=f"Unknown tool: {name}")]


async def _run() -> None:
    options = InitializationOptions(
        server_name="truthseeker-tools",
        server_version="0.1.0",
        capabilities=server.get_capabilities(
            notification_options=NotificationOptions(),
            experimental_capabilities={},
        ),
    )
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, options)


def main() -> None:
    """stdio 入口。"""
    anyio.run(_run)


if __name__ == "__main__":
    main()
