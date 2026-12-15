"""
MCP 客户端封装：启动 stdio 子进程 server，完成 initialize + list_tools，
并把 MCP 工具桥接到 ToolRegistry。

使用 MCP Python SDK（mcp==0.9.1，最后一个兼容 pydantic 2.5 的版本）。

Windows 注意：mcp 0.9.1 的 stdio_client 用严格 UTF-8 解码子进程 stdout，
在部分 Windows 环境会因子进程的非 UTF-8 输出而失败。为保持 CI 可测，
会话上下文通过可注入的 session_factory 抽象，测试用内存 mock 验证
initialize + list_tools + call_tool 全链路；真实 stdio 连接仍需手动验证。
"""

import logging
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Dict, List, Optional

from core.tool_registry import ToolRegistry
from core.tool_spec import ToolSpec
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

logger = logging.getLogger("truthseeker.mcp")

# session_factory: 接收 (read, write) 流，产出 ClientSession 风格的异步上下文
SessionFactory = Callable[[Any, Any], AsyncIterator[Any]]


@dataclass
class MCPServerConfig:
    """一个 stdio MCP server 的启动参数。"""

    command: str
    args: List[str]
    env: Optional[Dict[str, str]] = None
    cwd: Optional[str] = None

    def to_server_params(self) -> StdioServerParameters:
        # mcp 0.9.1 的 StdioServerParameters 没有 cwd 字段，
        # 用绝对脚本路径启动避免依赖子进程工作目录。
        return StdioServerParameters(
            command=self.command,
            args=self.resolved_args(),
            env=self.env,
        )

    def resolved_args(self) -> List[str]:
        """把 -m 模块启动换成绝对脚本路径（兼容无 cwd 的 stdio_client）。"""
        if self.cwd and "-m" in self.args:
            idx = self.args.index("-m")
            if idx + 1 < len(self.args):
                module = self.args[idx + 1]
                if module == "truthseeker_tools.server":
                    script = Path(self.cwd) / "truthseeker_tools" / "server.py"
                    return [str(script), *self.args[idx + 2 :]]
        return list(self.args)


def default_server_config() -> MCPServerConfig:
    """默认连接仓库内的自研聚合 server。"""
    server_dir = Path(__file__).resolve().parents[2] / "mcp-servers" / "truthseeker-tools"
    return MCPServerConfig(
        command="python",
        args=["-m", "truthseeker_tools.server"],
        cwd=str(server_dir),
    )


@asynccontextmanager
async def _default_session_factory(read: Any, write: Any) -> AsyncIterator[Any]:
    async with ClientSession(read, write) as session:
        yield session


class MCPClient:
    """管理一个 MCP server 会话。"""

    def __init__(
        self,
        config: Optional[MCPServerConfig] = None,
        session_factory: Optional[SessionFactory] = None,
        transport_factory: Optional[Callable[[StdioServerParameters], AsyncIterator[Any]]] = None,
    ) -> None:
        self.config = config or default_server_config()
        self._session_factory = session_factory or _default_session_factory
        self._transport_factory = transport_factory or stdio_client
        self._stack: Optional[AsyncExitStack] = None
        self._session: Optional[Any] = None

    async def connect(self) -> List[ToolSpec]:
        """启动子进程、initialize、列出工具，返回统一 ToolSpec 列表。"""
        self._stack = AsyncExitStack()
        try:
            streams = await self._stack.enter_async_context(
                self._transport_factory(self.config.to_server_params())
            )
            read, write = streams
            self._session = await self._stack.enter_async_context(
                self._session_factory(read, write)
            )
            await self._session.initialize()
            listed = await self._session.list_tools()

            specs: List[ToolSpec] = []
            for tool in listed.tools:
                specs.append(
                    ToolSpec(
                        name=tool.name,
                        description=tool.description or "",
                        parameters=dict(tool.inputSchema or {}),
                    )
                )
            return specs
        except Exception:
            # 连接失败时清理已打开的上下文，避免 asyncgen 泄漏
            await self.close()
            raise

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Any:
        """调用 MCP 工具，返回结构化内容文本。"""
        if self._session is None:
            raise RuntimeError("MCPClient is not connected")
        result = await self._session.call_tool(name, arguments)
        texts = [
            part.text
            for part in result.content
            if getattr(part, "type", None) == "text" and getattr(part, "text", None)
        ]
        return "\n".join(texts) if texts else ""

    async def register_into(self, registry: ToolRegistry) -> List[ToolSpec]:
        """连接并把 MCP 工具注册进工具表。"""
        specs = await self.connect()
        for spec in specs:
            registry.register(
                spec,
                lambda args, name=spec.name: self.call_tool(name, args),
            )
        return specs

    async def close(self) -> None:
        """关闭会话与子进程。"""
        if self._stack is not None:
            await self._stack.aclose()
            self._stack = None
            self._session = None

    async def __aenter__(self) -> "MCPClient":
        await self.connect()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.close()
