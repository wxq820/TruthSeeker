"""Agent 循环行为测试：自然收敛、多步工具调用、参数格式兼容、步数上限。"""

import asyncio
import json

import pytest
from core.agent_loop import AgentResult, ModelReply, agent_loop
from core.tool_registry import ToolRegistry
from core.tool_spec import ToolSpec


def _search_spec() -> ToolSpec:
    return ToolSpec(
        name="search",
        description="搜索",
        parameters={
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    )


@pytest.mark.asyncio()
async def test_natural_convergence_no_tool_calls():
    """模型不发工具调用时直接返回，只调用 1 次。"""
    calls = []

    async def caller(messages, tools):
        calls.append((messages, tools))
        return ModelReply(text="final answer")

    result = await agent_loop(
        [{"role": "user", "content": "hello"}], caller
    )
    assert isinstance(result, AgentResult)
    assert result.text == "final answer"
    assert result.steps == 1
    assert result.tool_call_count == 0
    assert result.converged_naturally is True
    assert len(calls) == 1


@pytest.mark.asyncio()
async def test_multistep_tool_then_final():
    """第 1 次返回 tool_calls，第 2 次返回最终文本；最终文本来自模型（含工具信息）。"""
    registry = ToolRegistry()
    registry.register(_search_spec(), lambda args: asyncio.sleep(0, result="Python 3.12 released"))

    model_calls = 0

    async def caller(messages, tools):
        nonlocal model_calls
        model_calls += 1
        if model_calls == 1:
            return ModelReply(
                text="",
                tool_calls=[
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {
                            "name": "search",
                            "arguments": json.dumps({"query": "python release"}),
                        },
                    }
                ],
            )
        # 第 2 次：断言对话里含工具结果
        tool_msgs = [m for m in messages if m["role"] == "tool"]
        assert len(tool_msgs) == 1
        assert "Python 3.12" in tool_msgs[0]["content"]
        return ModelReply(text="根据搜索结果：Python 3.12 released")

    result = await agent_loop(
        [{"role": "user", "content": "最新 Python 版本?"}],
        caller,
        tool_registry=registry,
    )

    assert model_calls == 2
    assert result.steps == 2
    assert result.tool_call_count == 1
    assert "Python 3.12" in result.text
    assert result.converged_naturally is True


@pytest.mark.asyncio()
async def test_tools_passed_in_openai_format():
    """模型接收到的 tools 参数是 OpenAI tools 数组。"""
    seen = {}

    async def caller(messages, tools):
        seen["tools"] = tools
        return ModelReply(text="done")

    spec = _search_spec()
    await agent_loop([], caller, tools=[spec])
    assert seen["tools"] == [spec.to_openai()]


@pytest.mark.asyncio()
async def test_anthropic_style_call_arguments():
    """兼容 Anthropic 风格 name/input 的 tool_call。"""
    registry = ToolRegistry()
    registry.register(_search_spec(), lambda args: asyncio.sleep(0, result={"hit": args["query"]}))

    async def caller(messages, tools):
        tool_msgs = [m for m in messages if m["role"] == "tool"]
        if tool_msgs:
            return ModelReply(text="done")
        return ModelReply(
            text="",
            tool_calls=[{"name": "search", "input": {"query": "anthropic"}}],
        )

    result = await agent_loop([], caller, tool_registry=registry)
    assert result.tool_call_count == 1
    assert "done" == result.text


@pytest.mark.asyncio()
async def test_invalid_json_arguments_degrade():
    """非法 JSON 参数不崩溃，交给工具校验返回错误。"""
    registry = ToolRegistry()
    registry.register(_search_spec(), lambda args: asyncio.sleep(0, result="ok"))

    async def caller(messages, tools):
        if not any(m["role"] == "tool" for m in messages):
            return ModelReply(
                text="",
                tool_calls=[
                    {
                        "function": {
                            "name": "search",
                            "arguments": "{not json",
                        }
                    }
                ],
            )
        return ModelReply(text="recovered")

    result = await agent_loop([], caller, tool_registry=registry)
    assert result.tool_call_count == 1
    assert result.text == "recovered"


@pytest.mark.asyncio()
async def test_max_steps_stop():
    """模型一直发工具调用时按 max_steps 停止，标记未自然收敛。"""
    registry = ToolRegistry()
    registry.register(_search_spec(), lambda args: asyncio.sleep(0, result="r"))

    calls = 0

    async def caller(messages, tools):
        nonlocal calls
        calls += 1
        return ModelReply(
            text=f"step-{calls}",
            tool_calls=[
                {"function": {"name": "search", "arguments": '{"query":"x"}'}}
            ],
        )

    result = await agent_loop([], caller, tool_registry=registry, max_steps=3)
    assert calls == 3
    assert result.steps == 3
    assert result.tool_call_count == 3
    assert result.converged_naturally is False


@pytest.mark.asyncio()
async def test_unknown_tool_does_not_crash():
    """调用未注册工具时返回错误提示给模型，循环继续。"""
    registry = ToolRegistry()

    async def caller(messages, tools):
        if not any(m["role"] == "tool" for m in messages):
            return ModelReply(
                text="",
                tool_calls=[{"function": {"name": "missing", "arguments": "{}"}}],
            )
        assert "[工具错误]" in next(m for m in messages if m["role"] == "tool")["content"]
        return ModelReply(text="handled")

    result = await agent_loop([], caller, tool_registry=registry)
    assert result.text == "handled"


def test_max_steps_validation():
    async def caller(messages, tools):
        return ModelReply(text="x")

    with pytest.raises(ValueError, match="max_steps"):
        asyncio.run(agent_loop([], caller, max_steps=0))


def test_input_messages_not_mutated():
    """循环不修改调用方传入的 messages 列表。"""
    original = [{"role": "user", "content": "q"}]

    async def caller(messages, tools):
        if len(messages) == 1:
            return ModelReply(
                text="",
                tool_calls=[{"function": {"name": "x", "arguments": "{}"}}],
            )
        return ModelReply(text="done")

    asyncio.run(agent_loop(original, caller))
    assert original == [{"role": "user", "content": "q"}]
