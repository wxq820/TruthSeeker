"""C6: 循环内异步权限等待测试 —— 用 asyncio.Event 而非轮询 sleep。

关键断言：
  - mutating 工具触发 confirm，agent 循环真的阻塞等待
  - 用户确认后循环继续，工具被执行
  - 拒绝时工具不执行
  - state_callback 收到 WAITING_TOOL_PERMISSION 与恢复通知
"""

import asyncio

import pytest
from core.agent_loop import ModelReply, PermissionRequest, agent_loop
from core.tool_registry import ToolRegistry
from core.tool_spec import ToolSpec


def _mutating_spec():
    return ToolSpec(
        name="write_file",
        description="写文件",
        parameters={
            "type": "object",
            "properties": {"message": {"type": "string"}},
            "required": ["message"],
        },
        permission="mutating",
    )


def _tool_call():
    return {"id": "call-1", "function": {"name": "write_file", "arguments": '{"message":"hello"}'}}


@pytest.mark.asyncio()
async def test_mutating_waits_for_confirmation_then_executes():
    """循环阻塞等待 Event，set() 后继续执行工具。"""
    event = asyncio.Event()
    permission_requests = []
    executed = []

    async def permission_callback(req: PermissionRequest):
        permission_requests.append(req)
        await event.wait()  # ← 真正的异步等待，不是轮询
        return True

    registry = ToolRegistry()
    registry.register(
        _mutating_spec(),
        lambda args: asyncio.sleep(0, result=executed.append(args) or "written"),
    )

    states = []

    async def state_callback(state, payload):
        states.append(state)

    model_calls = 0

    async def caller(messages, tools):
        nonlocal model_calls
        model_calls += 1
        if model_calls == 1:
            return ModelReply(text="", tool_calls=[_tool_call()])
        tool_msgs = [m for m in messages if m["role"] == "tool"]
        assert len(tool_msgs) == 1
        assert "written" in tool_msgs[0]["content"]
        return ModelReply(text="done")

    task = asyncio.create_task(
        agent_loop(
            [],
            caller,
            tool_registry=registry,
            tools=[_mutating_spec()],
            retry_delay=0,
            permission_callback=permission_callback,
            state_callback=state_callback,
        )
    )

    # 等循环跑到确认点：state_callback 已发出 WAITING_TOOL_PERMISSION
    for _ in range(100):
        if "WAITING_TOOL_PERMISSION" in states:
            break
        await asyncio.sleep(0.01)
    assert "WAITING_TOOL_PERMISSION" in states
    assert not task.done(), "agent loop should be blocked waiting for permission"
    assert len(permission_requests) == 1
    assert permission_requests[0].tool_name == "write_file"
    assert permission_requests[0].arguments == {"message": "hello"}

    event.set()
    result = await asyncio.wait_for(task, timeout=2)

    assert result.tool_call_count == 1
    assert result.text == "done"
    assert executed == [{"message": "hello"}]
    assert states[-1] == "MODEL_GENERATING"  # 确认后恢复
    assert model_calls == 2


@pytest.mark.asyncio()
async def test_mutating_rejected_tool_not_executed():
    """用户拒绝 → 工具不执行，模型收到提示，辩论继续。"""
    executed = []

    async def permission_callback(req: PermissionRequest):
        return False

    registry = ToolRegistry()
    registry.register(
        _mutating_spec(),
        lambda args: asyncio.sleep(0, result=executed.append(args)),
    )

    calls = 0

    async def caller(messages, tools):
        nonlocal calls
        calls += 1
        if calls == 1:
            return ModelReply(text="", tool_calls=[_tool_call()])
        tool_msgs = [m for m in messages if m["role"] == "tool"]
        assert "拒绝" in tool_msgs[0]["content"]
        return ModelReply(text="已取消写操作")

    result = await agent_loop(
        [],
        caller,
        tool_registry=registry,
        tools=[_mutating_spec()],
        retry_delay=0,
        permission_callback=permission_callback,
    )
    assert executed == []
    assert result.verification_status == "unavailable"
    assert result.text == "已取消写操作"


@pytest.mark.asyncio()
async def test_no_callback_denies_mutating_by_default():
    """未提供确认回调时，mutating 工具默认拒绝（安全默认）。"""
    executed = []
    registry = ToolRegistry()
    registry.register(
        _mutating_spec(),
        lambda args: asyncio.sleep(0, result=executed.append(args)),
    )

    async def caller(messages, tools):
        if not any(m["role"] == "tool" for m in messages):
            return ModelReply(text="", tool_calls=[_tool_call()])
        return ModelReply(text="done")

    result = await agent_loop(
        [], caller, tool_registry=registry, tools=[_mutating_spec()], retry_delay=0
    )
    assert executed == []
    assert result.verification_status == "unavailable"


@pytest.mark.asyncio()
async def test_dangerous_always_denied_even_with_callback():
    """dangerous 工具即使提供了确认回调也直接拒绝 + 审计。"""
    executed = []
    confirmed = []
    dangerous_spec = ToolSpec(
        name="delete_file",
        description="删文件",
        parameters={"type": "object", "properties": {"message": {"type": "string"}}},
        permission="dangerous",
    )
    registry = ToolRegistry()
    registry.register(
        dangerous_spec,
        lambda args: asyncio.sleep(0, result=executed.append(args)),
    )

    async def permission_callback(req: PermissionRequest):
        confirmed.append(req)
        return True

    async def caller(messages, tools):
        if not any(m["role"] == "tool" for m in messages):
            return ModelReply(
                text="",
                tool_calls=[
                    {
                        "id": "call-d",
                        "function": {"name": "delete_file", "arguments": '{"message":"x"}'},
                    }
                ],
            )
        return ModelReply(text="done")

    result = await agent_loop(
        [],
        caller,
        tool_registry=registry,
        tools=[dangerous_spec],
        retry_delay=0,
        permission_callback=permission_callback,
    )
    assert executed == []
    assert confirmed == []  # dangerous 不走确认流程
    assert "安全拦截" in result.text or result.verification_status == "unavailable"


def test_permission_request_payload():
    """PermissionRequest.to_dict() 提供完整字段供前端弹窗渲染。"""
    req = PermissionRequest("r1", "write_file", {"message": "x"}, "call-1")
    assert req.to_dict() == {
        "request_id": "r1",
        "tool_name": "write_file",
        "arguments": {"message": "x"},
        "call_id": "call-1",
    }
