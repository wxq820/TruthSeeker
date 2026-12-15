"""C4 鲁棒性测试：三层终止、错误降级、收敛兜底、结果截断、验证状态。"""

import asyncio

import pytest
from core.agent_loop import (
    VERIFICATION_HINT,
    AgentResult,
    ModelReply,
    agent_loop,
    truncate_tool_result,
)
from core.errors import AgentError, ModelError, ToolError, ToolTimeout
from core.tool_registry import ToolRegistry
from core.tool_spec import ToolSpec


def _spec():
    return ToolSpec(
        name="search",
        description="搜索",
        parameters={
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    )


def _tool_call(query="x"):
    return {"function": {"name": "search", "arguments": f'{{"query":"{query}"}}'}}


def _registry_with(handler):
    reg = ToolRegistry()
    reg.register(_spec(), handler)
    return reg


# ---------- 场景 1：工具超时 → 重试 1 次后降级，辩论继续 ----------

@pytest.mark.asyncio()
async def test_tool_timeout_retry_then_degrade():
    attempts = []

    async def flaky(args):
        attempts.append(args)
        raise ToolTimeout("search", 1.0, "timeout")

    reg = _registry_with(flaky)
    model_calls = 0

    async def caller(messages, tools):
        nonlocal model_calls
        model_calls += 1
        if model_calls == 1:
            return ModelReply(text="", tool_calls=[_tool_call()])
        assert any(TOOL_UNAVAILABLE in str(m.get("content", "")) for m in messages)
        return ModelReply(text="未核实的引用")

    result = await agent_loop(
        [], caller, tool_registry=reg, retry_delay=0
    )
    assert len(attempts) == 2  # 重试了 1 次
    assert result.tool_call_count == 1
    assert result.verification_status == "unavailable"
    assert result.text == "未核实的引用"


TOOL_UNAVAILABLE = "工具不可用"


# ---------- 场景 2：工具返回 500（ToolError）→ 同上 ----------

@pytest.mark.asyncio()
async def test_tool_error_500_retry_then_degrade():
    attempts = []

    async def failing(args):
        attempts.append(1)
        raise ToolError("search", "HTTP 500")

    reg = _registry_with(failing)

    async def caller(messages, tools):
        if not any(m["role"] == "tool" for m in messages):
            return ModelReply(text="", tool_calls=[_tool_call()])
        return ModelReply(text="继续回答")

    result = await agent_loop([], caller, tool_registry=reg, retry_delay=0)
    assert len(attempts) == 2
    assert result.verification_status == "unavailable"


# ---------- 场景 3：工具返回超大内容 → 截断到 4000 ----------

@pytest.mark.asyncio()
async def test_large_tool_result_truncated():
    reg = _registry_with(lambda args: asyncio.sleep(0, result="x" * 5000))

    async def caller(messages, tools):
        tool_msgs = [m for m in messages if m["role"] == "tool"]
        if not tool_msgs:
            return ModelReply(text="", tool_calls=[_tool_call()])
        assert len(tool_msgs[0]["content"]) < 4100
        assert "已截断" in tool_msgs[0]["content"]
        return ModelReply(text="done")

    result = await agent_loop([], caller, tool_registry=reg, retry_delay=0)
    assert result.verification_status == "verified"


def test_truncate_helper():
    short = truncate_tool_result("abc")
    assert short == "abc"
    long = truncate_tool_result("x" * 5000)
    assert len(long) < 4100
    assert "原长 5000" in long


# ---------- 场景 4：模型连续调用工具不收敛 → 步数上限 ----------

@pytest.mark.asyncio()
async def test_max_steps_termination():
    reg = _registry_with(lambda args: asyncio.sleep(0, result="ok"))
    calls = 0

    async def caller(messages, tools):
        nonlocal calls
        calls += 1
        return ModelReply(text=f"step-{calls}", tool_calls=[_tool_call()])

    result = await agent_loop([], caller, tool_registry=reg, max_steps=3, retry_delay=0)
    assert calls == 3
    assert result.termination == "max_steps"
    assert result.converged_naturally is False
    assert result.steps == 3


# ---------- 场景 5：模型假装查完了但没调工具 → 收敛兜底注入提示 ----------

@pytest.mark.asyncio()
async def test_suspicion_hint_injection():
    """模型第 1 次说怀疑但未调用工具 → 第 2 次收到兜底提示。"""
    reg = _registry_with(lambda args: asyncio.sleep(0, result="核实结果"))
    seen_messages = []

    async def caller(messages, tools):
        seen_messages.append(list(messages))
        if len(seen_messages) == 1:
            return ModelReply(text="我怀疑这条引用是幻觉")
        # 第 2 次：确认收到兜底提示
        assert any(VERIFICATION_HINT in str(m.get("content", "")) for m in messages)
        return ModelReply(text="已核实，无幻觉")

    result = await agent_loop([], caller, tool_registry=reg, retry_delay=0)
    assert len(seen_messages) == 2
    assert result.termination == "natural"
    assert "已核实" in result.text


@pytest.mark.asyncio()
async def test_no_hint_without_tool_registry():
    """无工具注册时不注入提示（避免无意义的查证要求）。"""
    calls = 0

    async def caller(messages, tools):
        nonlocal calls
        calls += 1
        return ModelReply(text="我怀疑这条引用")

    result = await agent_loop([], caller, retry_delay=0)
    assert calls == 1
    assert result.termination == "natural"


# ---------- 场景 6：模型 API 报错 → 标注错误，辩论不中断 ----------

@pytest.mark.asyncio()
async def test_model_error_does_not_crash():
    async def caller(messages, tools):
        raise ModelError("gpt-4", "HTTP 401")

    result = await agent_loop([], caller, retry_delay=0)
    assert result.termination == "model_error"
    assert result.verification_status == "unavailable"
    assert "401" in result.text
    assert isinstance(result, AgentResult)


@pytest.mark.asyncio()
async def test_generic_model_exception_degrades():
    async def caller(messages, tools):
        raise RuntimeError("connection reset")

    result = await agent_loop([], caller, retry_delay=0)
    assert result.termination == "model_error"
    assert "connection reset" in result.text


# ---------- 场景 7：token 预算终止（复用 A6 check_budget） ----------

@pytest.mark.asyncio()
async def test_token_budget_termination():
    reg = _registry_with(lambda args: asyncio.sleep(0, result="ok"))
    calls = 0

    async def caller(messages, tools):
        nonlocal calls
        calls += 1
        return ModelReply(text=f"step-{calls}", tool_calls=[_tool_call()])

    # 极小预算：初始对话就超预算，模型不会被调用，立即终止
    result = await agent_loop(
        [{"role": "user", "content": "question"}],
        caller,
        tool_registry=reg,
        token_budget=1,
        max_steps=8,
        retry_delay=0,
    )
    assert result.termination == "token_budget"
    assert result.converged_naturally is False
    assert calls == 0  # 预算在模型调用前就触发
    assert result.used_tokens >= 1


@pytest.mark.asyncio()
async def test_token_budget_stops_after_first_step():
    """预算在模型调用后、第二轮前触发（更贴近真实场景）。"""
    reg = _registry_with(lambda args: asyncio.sleep(0, result="ok" * 20))
    calls = 0

    async def caller(messages, tools):
        nonlocal calls
        calls += 1
        return ModelReply(text=f"step-{calls}", tool_calls=[_tool_call()])

    # 预算 30：初始短消息不超，但工具结果累积后超
    result = await agent_loop(
        [{"role": "user", "content": "q"}],
        caller,
        tool_registry=reg,
        token_budget=30,
        max_steps=8,
        retry_delay=0,
    )
    assert result.termination == "token_budget"
    assert 1 <= calls <= 2  # 具体在第几轮触发取决于 token 估算值
    assert result.tool_call_count == calls


@pytest.mark.asyncio()
async def test_token_budget_zero_is_unlimited():
    calls = 0

    async def caller(messages, tools):
        nonlocal calls
        calls += 1
        if calls < 3:
            return ModelReply(text="", tool_calls=[_tool_call()])
        return ModelReply(text="done")

    reg = _registry_with(lambda args: asyncio.sleep(0, result="ok"))
    result = await agent_loop(
        [], caller, tool_registry=reg, token_budget=0, retry_delay=0
    )
    assert result.termination == "natural"
    assert calls == 3


# ---------- 场景 8：verification_status 三态 ----------

@pytest.mark.asyncio()
async def test_verification_status_variants():
    reg_ok = _registry_with(lambda args: asyncio.sleep(0, result="ok"))

    # verified: 有工具调用且全部成功
    async def caller_verified(messages, tools):
        if not any(m["role"] == "tool" for m in messages):
            return ModelReply(text="", tool_calls=[_tool_call()])
        return ModelReply(text="done")

    r1 = await agent_loop([], caller_verified, tool_registry=reg_ok, retry_delay=0)
    assert r1.verification_status == "verified"

    # unavailable: 工具失败
    reg_bad = _registry_with(_always_fail)

    async def caller_unavailable(messages, tools):
        if not any(m["role"] == "tool" for m in messages):
            return ModelReply(text="", tool_calls=[_tool_call()])
        return ModelReply(text="done")

    r2 = await agent_loop([], caller_unavailable, tool_registry=reg_bad, retry_delay=0)
    assert r2.verification_status == "unavailable"

    # unverified: 没有工具调用
    async def caller_unverified(messages, tools):
        return ModelReply(text="done")

    r3 = await agent_loop([], caller_unverified, retry_delay=0)
    assert r3.verification_status == "unverified"


async def _always_fail(args):
    raise ToolError("search", "fail")


def test_error_types():
    assert issubclass(ToolTimeout, ToolError)
    assert issubclass(ToolError, AgentError)
    assert issubclass(ModelError, AgentError)
