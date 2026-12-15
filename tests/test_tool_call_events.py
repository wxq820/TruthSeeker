"""C8: 工具调用三态事件（running/success/error）测试。"""

import asyncio

import pytest
from core.agent_loop import ModelReply, agent_loop
from core.tool_registry import ToolRegistry
from core.tool_spec import ToolSpec


def _spec(name: str) -> ToolSpec:
    return ToolSpec(name=name, description=name, parameters={"type": "object", "properties": {}})


@pytest.mark.asyncio()
async def test_tool_event_success_three_states():
    """成功工具：running → success，顺序正确，含参数与耗时。"""
    events = []
    registry = ToolRegistry()
    registry.register(
        _spec("web_search"),
        lambda args: asyncio.sleep(0, result="found it"),
    )
    call_count = 0

    async def caller(messages, tools):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return ModelReply(text="", tool_calls=[{"id": "c1", "function": {"name": "web_search", "arguments": {"query": "x"}}}])
        return ModelReply(text="done")

    await agent_loop(
        [{"role": "user", "content": "q"}],
        caller,
        tool_registry=registry,
        tool_event_callback=events.append,
    )

    assert [e["status"] for e in events] == ["running", "success"]
    assert events[0]["tool_call_id"] == "c1"
    assert events[0]["tool_name"] == "web_search"
    assert events[0]["arguments"] == {"query": "x"}
    assert events[1]["result_preview"] == "found it"
    assert events[1]["elapsed_ms"] >= 0


@pytest.mark.asyncio()
async def test_tool_event_error_state():
    """失败工具：running → error，result_preview 含失败原因。"""
    events = []
    registry = ToolRegistry()
    registry.register(
        _spec("search"),
        lambda args: (_ for _ in ()).throw(RuntimeError("api down")),
    )
    call_count = 0

    async def caller(messages, tools):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return ModelReply(text="", tool_calls=[{"id": "c2", "function": {"name": "search", "arguments": {}}}])
        return ModelReply(text="failed")

    await agent_loop(
        [{"role": "user", "content": "q"}],
        caller,
        tool_registry=registry,
        tool_event_callback=events.append,
    )

    assert [e["status"] for e in events] == ["running", "error"]
    assert "api down" in events[1]["result_preview"]


@pytest.mark.asyncio()
async def test_tool_event_parallel_order():
    """并发工具：每个工具的 running 在前，success 在后，按请求顺序。"""
    events = []
    registry = ToolRegistry()
    for name in ("a", "b"):
        registry.register(
            _spec(name),
            lambda args: asyncio.sleep(0, result="ok"),
        )
    call_count = 0

    async def caller(messages, tools):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return ModelReply(
                text="",
                tool_calls=[
                    {"id": "id-a", "function": {"name": "a", "arguments": {}}},
                    {"id": "id-b", "function": {"name": "b", "arguments": {}}},
                ],
            )
        return ModelReply(text="done")

    await agent_loop(
        [{"role": "user", "content": "q"}],
        caller,
        tool_registry=registry,
        tool_event_callback=events.append,
    )

    assert [e["status"] for e in events] == ["running", "running", "success", "success"]
    assert [e["tool_call_id"] for e in events[:2]] == ["id-a", "id-b"]
    assert [e["tool_call_id"] for e in events[2:]] == ["id-a", "id-b"]

