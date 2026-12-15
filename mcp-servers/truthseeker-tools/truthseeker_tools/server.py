"""
TruthSeeker 聚合 MCP server（C1 骨架）。

以 stdio 模式运行，用 mcp==0.9.1 的低层 Server API 暴露工具列表。
C1 阶段只注册一个 ping 工具用于验证 initialize + list_tools + call_tool 全链路；
真实搜索工具在 C2 接入。
"""

import anyio
from mcp.server import NotificationOptions, Server
from mcp.server.models import InitializationOptions
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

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
        )
    ]


@server.call_tool()
async def handle_call_tool(name: str, arguments: dict | None) -> list[TextContent]:
    """分发工具调用。"""
    if name != "ping":
        return [TextContent(type="text", text=f"Unknown tool: {name}")]
    message = (arguments or {}).get("message", "")
    return [TextContent(type="text", text=f"pong: {message}")]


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
