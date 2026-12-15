"""C5: 并发工具调用测试 —— 证明"懂异步"的核心用例。

关键断言：3 个各 sleep 0.3s 的工具，并发执行总耗时 ≈0.3s（不是 0.9s）。
"""

import asyncio
import time

import pytest
from core.agent_loop import ModelReply, agent_loop
from core.tool_registry import ToolRegistry
from core.tool_spec import ToolSpec


def _specs(names: list[str]) -> list[ToolSpec]:
    return [
        ToolSpec(
            name=name,
            description=f"tool {name}",
            parameters={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        )
        for name in names
    ]


def _tool_calls(ids: list[str]) -> list[dict]:
    return [
        {
            "id": call_id,
            "type": "function",
            "function": {"name": call_id, "arguments": f'{{"query":"{call_id}"}}'},
        }
        for call_id in ids
    ]


@pytest.mark.asyncio()
async def test_three_tools_run_concurrently():
    """3 个 0.3s 工具并发执行，总耗时 ≈0.3s 而非 0.9s。"""
    registry = ToolRegistry()
    for name in ("a", "b", "c"):
        registry.register(_specs([name])[0], _slow_handler)

    model_calls = 0

    async def caller(messages, tools):
        nonlocal model_calls
        model_calls += 1
        if model_calls == 1:
            return ModelReply(text="", tool_calls=_tool_calls(["a", "b", "c"]))
        return ModelReply(text="done")

    start = time.monotonic()
    result = await agent_loop(
        [{"role": "user", "content": "q"}],
        caller,
        tool_registry=registry,
        tools=_specs(["a", "b", "c"]),
        retry_delay=0,
    )
    elapsed = time.monotonic() - start

    assert result.tool_call_count == 3
    assert result.text == "done"
    assert elapsed < 0.6, f"tools ran serially: {elapsed:.3f}s (expected ~0.3s)"


async def _slow_handler(args):
    await asyncio.sleep(0.3)
    return f"result:{args['query']}"


@pytest.mark.asyncio()
async def test_concurrency_limit_enforced():
    """并发上限=2 时，3 个 0.3s 工具总耗时 ≈0.6s（2 批）。"""
    registry = ToolRegistry()
    for name in ("a", "b", "c"):
        registry.register(_specs([name])[0], _slow_handler)

    calls = 0

    async def caller(messages, tools):
        nonlocal calls
        calls += 1
        if calls == 1:
            return ModelReply(text="", tool_calls=_tool_calls(["a", "b", "c"]))
        return ModelReply(text="done")

    start = time.monotonic()
    await agent_loop(
        [],
        caller,
        tool_registry=registry,
        tools=_specs(["a", "b", "c"]),
        max_concurrent_tools=2,
        retry_delay=0,
    )
    elapsed = time.monotonic() - start

    # 2 批：约 0.6s；允许一点调度开销
    assert 0.55 <= elapsed < 0.95, f"unexpected timing: {elapsed:.3f}s"


@pytest.mark.asyncio()
async def test_partial_failure_does_not_block_others():
    """一个工具失败不影响另外两个的结果；失败的仍回填错误提示。"""
    registry = ToolRegistry()
    registry.register(_specs(["ok1"])[0], lambda args: asyncio.sleep(0.05, result="r1"))
    registry.register(_specs(["ok2"])[0], lambda args: asyncio.sleep(0.05, result="r2"))
    registry.register(_specs(["bad"])[0], _fail_handler)

    seen_messages = []

    async def caller(messages, tools):
        seen_messages.append(list(messages))
        if len(seen_messages) == 1:
            return ModelReply(text="", tool_calls=_tool_calls(["bad", "ok1", "ok2"]))
        return ModelReply(text="done")

    result = await agent_loop(
        [],
        caller,
        tool_registry=registry,
        tools=_specs(["bad", "ok1", "ok2"]),
        retry_delay=0,
    )

    assert result.tool_call_count == 3
    tool_msgs = [m for m in seen_messages[-1] if m["role"] == "tool"]
    assert len(tool_msgs) == 3
    contents = [m["content"] for m in tool_msgs]
    assert any("retried once" in c for c in contents)
    assert any("r1" in c for c in contents)
    assert any("r2" in c for c in contents)
    assert result.verification_status == "unavailable"


async def _fail_handler(args):
    raise RuntimeError("boom")


@pytest.mark.asyncio()
async def test_results_keyed_by_tool_call_id():
    """每个 tool message 的 tool_call_id 与 assistant tool_calls 的 id 一一对应。"""
    registry = ToolRegistry()
    for name in ("a", "b", "c"):
        registry.register(_specs([name])[0], lambda args: asyncio.sleep(0, result=args["query"]))

    seen = []

    async def caller(messages, tools):
        seen.append(list(messages))
        if len(seen) == 1:
            return ModelReply(
                text="",
                tool_calls=[
                    {"id": "id-a", "function": {"name": "a", "arguments": '{"query":"a"}'}},
                    {"id": "id-b", "function": {"name": "b", "arguments": '{"query":"b"}'}},
                    {"id": "id-c", "function": {"name": "c", "arguments": '{"query":"c"}'}},
                ],
            )
        return ModelReply(text="done")

    await agent_loop(
        [],
        caller,
        tool_registry=registry,
        tools=_specs(["a", "b", "c"]),
        retry_delay=0,
    )

    assistant_msg = next(m for m in seen[-1] if m["role"] == "assistant" and m.get("tool_calls"))
    expected_ids = [tc["id"] for tc in assistant_msg["tool_calls"]]
    tool_ids = [m["tool_call_id"] for m in seen[-1] if m["role"] == "tool"]
    assert tool_ids == expected_ids == ["id-a", "id-b", "id-c"]

    # 内容也要按 id 对应（a 的结果含 'a'）
    contents = {m["tool_call_id"]: m["content"] for m in seen[-1] if m["role"] == "tool"}
    assert contents["id-a"] == "a"
    assert contents["id-b"] == "b"
    assert contents["id-c"] == "c"


@pytest.mark.asyncio()
async def test_registry_call_many_keeps_order():
    """ToolRegistry.call_many 并发但保序（C3 已有，C5 顺带验证）。"""
    registry = ToolRegistry()
    registry.register(_specs(["x"])[0], _slow_handler)
    from core.tool_registry import ToolCallRequest

    start = time.monotonic()
    results = await registry.call_many(
        [
            ToolCallRequest("x", {"query": "1"}, "c1"),
            ToolCallRequest("x", {"query": "2"}, "c2"),
            ToolCallRequest("x", {"query": "3"}, "c3"),
        ],
        concurrency=3,
    )
    elapsed = time.monotonic() - start

    assert [r.call_id for r in results] == ["c1", "c2", "c3"]
    assert elapsed < 0.6
