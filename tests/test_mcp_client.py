"""MCP client 测试：用内存 mock session 验证 initialize + list_tools + call_tool 全链路。

不依赖真实子进程，避免 Windows 上 mcp 0.9.1 stdio 的 UTF-8 解码问题，
CI 可离线稳定运行。真实 stdio 启动逻辑由 MCPServerConfig 的单元测试覆盖。
"""

from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
from core.mcp_client import MCPClient, MCPServerConfig, default_server_config
from core.tool_registry import ToolCallRequest, ToolRegistry


class MockSession:
    """模拟 ClientSession：记录 initialize 是否被调用。"""

    def __init__(self) -> None:
        self.initialized = False
        self.calls: list[tuple[str, dict]] = []

    async def initialize(self) -> None:
        self.initialized = True

    async def list_tools(self):
        assert self.initialized, "list_tools 前必须 initialize"
        return SimpleNamespace(
            tools=[
                SimpleNamespace(
                    name="ping",
                    description="连通性测试",
                    inputSchema={
                        "type": "object",
                        "properties": {"message": {"type": "string"}},
                        "required": ["message"],
                    },
                ),
                SimpleNamespace(
                    name="search",
                    description="搜索",
                    inputSchema={"type": "object", "properties": {"query": {"type": "string"}}},
                ),
            ]
        )

    async def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=f"called {name} with {arguments}")]
        )


@pytest.fixture()
def mock_client_factory():
    session = MockSession()

    @asynccontextmanager
    async def transport(params):
        yield ("read", "write")

    @asynccontextmanager
    async def session_factory(read, write):
        yield session

    def make_client():
        return MCPClient(
            config=MCPServerConfig(command="python", args=["-m", "fake.server"]),
            transport_factory=transport,
            session_factory=session_factory,
        )

    return make_client, session


@pytest.mark.asyncio()
async def test_connect_initialize_and_list_tools(mock_client_factory):
    make_client, session = mock_client_factory
    client = make_client()
    try:
        specs = await client.connect()
        assert session.initialized is True
        assert [s.name for s in specs] == ["ping", "search"]
        assert specs[0].description == "连通性测试"
        assert specs[0].parameters["required"] == ["message"]
    finally:
        await client.close()


@pytest.mark.asyncio()
async def test_call_tool(mock_client_factory):
    make_client, session = mock_client_factory
    client = make_client()
    try:
        await client.connect()
        result = await client.call_tool("ping", {"message": "hello"})
        assert "hello" in result
        assert session.calls == [("ping", {"message": "hello"})]
    finally:
        await client.close()


@pytest.mark.asyncio()
async def test_call_tool_before_connect_raises(mock_client_factory):
    make_client, _ = mock_client_factory
    client = make_client()
    with pytest.raises(RuntimeError, match="not connected"):
        await client.call_tool("ping", {})


@pytest.mark.asyncio()
async def test_register_into_registry(mock_client_factory):
    """MCP 工具能桥接到 ToolRegistry 并被正常调用。"""
    make_client, session = mock_client_factory
    registry = ToolRegistry()
    client = make_client()
    try:
        specs = await client.register_into(registry)
        assert any(s.name == "ping" for s in specs)
        result = await registry.call(ToolCallRequest("ping", {"message": "bridge"}))
        assert result.success is True
        assert "bridge" in result.result
        assert any(name == "ping" for name, _ in session.calls)
    finally:
        await client.close()


@pytest.mark.asyncio()
async def test_context_manager(mock_client_factory):
    make_client, session = mock_client_factory
    async with make_client() as client:
        assert session.initialized
        assert client._session is not None
    assert client._session is None


def test_server_config_resolves_to_absolute_script():
    """验证默认配置把 -m 模块启动换成绝对路径（兼容 mcp 0.9.1 无 cwd）。"""
    config = default_server_config()
    params = config.to_server_params()
    assert params.command == "python"
    assert len(params.args) >= 1
    assert params.args[0].endswith("truthseeker_tools" + "\\server.py") or params.args[
        0
    ].endswith("truthseeker_tools/server.py")


def test_server_config_keeps_non_module_args():
    config = MCPServerConfig(command="python", args=["script.py", "--flag"])
    assert config.resolved_args() == ["script.py", "--flag"]
