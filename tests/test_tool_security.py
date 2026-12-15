"""C6: 工具安全测试 —— 三级权限、参数白名单、校验统计。"""

import asyncio

import pytest
from core.tool_registry import ToolRegistry
from core.tool_security import (
    DecisionAction,
    PermissionLevel,
    ToolSecurityPolicy,
    ValidationStats,
)
from core.tool_spec import ToolSpec


def _spec(name="web_search", permission="read_only"):
    param_name = "query" if name == "web_search" else "message"
    return ToolSpec(
        name=name,
        description="test",
        parameters={
            "type": "object",
            "properties": {param_name: {"type": "string"}, "top_k": {"type": "integer"}},
            "required": [param_name],
        },
        permission=permission,
    )


# ---------- 三级权限 ----------

def test_read_only_allowed():
    decision = ToolSecurityPolicy().check("web_search", {"query": "python"})
    assert decision.action == DecisionAction.ALLOW
    assert decision.allowed


def test_mutating_requires_confirm():
    decision = ToolSecurityPolicy().check("write_file", {"message": "x"})
    assert decision.action == DecisionAction.REQUIRE_CONFIRM


def test_dangerous_denied():
    decision = ToolSecurityPolicy().check("delete_file", {"message": "x"})
    assert decision.action == DecisionAction.DENY
    assert decision.reason == "dangerous_tool_denied"


def test_permission_level_enum():
    assert PermissionLevel("read_only") == PermissionLevel.READ_ONLY
    assert PermissionLevel("mutating") == PermissionLevel.MUTATING
    assert PermissionLevel("dangerous") == PermissionLevel.DANGEROUS


# ---------- 参数白名单 ----------

@pytest.mark.parametrize(
    "args",
    [
        {"query": "x" * 501},          # 超长
        {"query": ""},                  # 空
        {"query": "abc\x00def"},        # 非法字符
        {"url": "file:///etc/passwd"},  # 非法 URL scheme
        {"top_k": 100},                 # 越界
        {"top_k": "5"},                 # 类型错误
        {"query": "x", "evil": 1},      # 未在白名单的参数
    ],
)
def test_param_validation_blocks(args):
    decision = ToolSecurityPolicy().check("web_search", args)
    assert decision.action == DecisionAction.DENY
    assert decision.violations


def test_param_validation_allows_valid():
    policy = ToolSecurityPolicy()
    for args in (
        {"query": "python 3.12"},
        {"query": "中文查询", "top_k": 5},
        {"url": "https://example.com/path?q=1"},
    ):
        assert policy.check("web_search", args).allowed


def test_url_scheme_allowlist():
    policy = ToolSecurityPolicy()
    assert policy.check("web_search", {"url": "http://example.com"}).allowed
    assert policy.check("web_search", {"url": "https://example.com"}).allowed
    assert policy.check("web_search", {"url": "javascript:alert(1)"}).action == DecisionAction.DENY
    assert policy.check("web_search", {"url": "file:///etc/passwd"}).action == DecisionAction.DENY


# ---------- 统计（参数正确率指标） ----------

def test_stats_accuracy():
    policy = ToolSecurityPolicy()
    policy.check("web_search", {"query": "ok"})         # pass
    policy.check("web_search", {"query": "x" * 501})    # block
    policy.check("delete_file", {"message": "x"})       # block (dangerous)
    data = policy.stats.to_dict()
    assert data["passed"] == 1
    assert data["blocked"] == 2
    assert data["total"] == 3
    assert data["accuracy"] == pytest.approx(1 / 3, abs=1e-3)
    assert "param_validation_failed" in data["block_reasons"]
    assert "dangerous_tool_denied" in data["block_reasons"]


def test_stats_empty_is_perfect():
    stats = ValidationStats()
    assert stats.accuracy == 1.0
    assert stats.to_dict()["total"] == 0


# ---------- ToolRegistry 集成 ----------

@pytest.mark.asyncio()
async def test_registry_blocks_dangerous():
    executed = []
    reg = ToolRegistry()
    reg.register(_spec("delete_file", "dangerous"), lambda args: asyncio.sleep(0, result=executed.append(args)))
    from core.tool_registry import ToolCallRequest

    result = await reg.call(ToolCallRequest("delete_file", {"message": "x"}))
    assert not result.success
    assert "安全拦截" in result.error
    assert executed == []


@pytest.mark.asyncio()
async def test_registry_blocks_bad_params():
    executed = []
    reg = ToolRegistry()
    reg.register(_spec(), lambda args: asyncio.sleep(0, result=executed.append(args)))
    from core.tool_registry import ToolCallRequest

    result = await reg.call(ToolCallRequest("web_search", {"query": "x" * 501}))
    assert not result.success
    assert "安全拦截" in result.error
    assert executed == []


@pytest.mark.asyncio()
async def test_registry_mutating_with_hook():
    executed = []
    confirmed = []

    async def hook(name, args, call_id):
        confirmed.append(name)
        return True

    reg = ToolRegistry(confirmation_hook=hook)
    reg.register(_spec("write_file", "mutating"), lambda args: asyncio.sleep(0, result=executed.append(args)))
    from core.tool_registry import ToolCallRequest

    result = await reg.call(ToolCallRequest("write_file", {"message": "hello"}))
    assert result.success
    assert confirmed == ["write_file"]
    assert executed == [{"message": "hello"}]


@pytest.mark.asyncio()
async def test_registry_rejects_invalid_permission():
    reg = ToolRegistry()
    with pytest.raises(ValueError, match="invalid permission"):
        reg.register(_spec("weird", "super_admin"), lambda args: asyncio.sleep(0))
