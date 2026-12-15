"""工具注册与分发测试。"""

import asyncio

import pytest
from core.tool_registry import ToolCallRequest, ToolRegistry, ToolValidationError
from core.tool_spec import ToolSpec


def _search_spec():
    return ToolSpec(
        name="search",
        description="搜索",
        parameters={
            "type": "object",
            "properties": {"query": {"type": "string"}, "top_k": {"type": "integer"}},
            "required": ["query"],
        },
    )


@pytest.fixture()
def registry():
    reg = ToolRegistry()
    reg.register(_search_spec(), lambda args: asyncio.sleep(0, result={"hits": [args["query"]]}))
    return reg


def test_register_and_list(registry):
    assert registry.has("search")
    assert [s.name for s in registry.list_specs()] == ["search"]
    assert registry.get_spec("search").description == "搜索"


def test_unregister(registry):
    assert registry.unregister("search") is True
    assert registry.unregister("search") is False
    assert not registry.has("search")


def test_reject_empty_name():
    reg = ToolRegistry()
    with pytest.raises(ValueError):
        reg.register(ToolSpec(name="", description="x"), lambda args: asyncio.sleep(0))


def test_validate_required(registry):
    with pytest.raises(ToolValidationError, match="query"):
        registry.validate("search", {})
    registry.validate("search", {"query": "abc"})


def test_validate_type(registry):
    with pytest.raises(ToolValidationError, match="string"):
        registry.validate("search", {"query": 123})


def test_validate_unknown_tool(registry):
    with pytest.raises(ToolValidationError, match="Unknown"):
        registry.validate("nope", {})


@pytest.mark.asyncio()
async def test_call_success(registry):
    result = await registry.call(ToolCallRequest("search", {"query": "python"}, "c1"))
    assert result.success is True
    assert result.result == {"hits": ["python"]}
    assert result.call_id == "c1"


@pytest.mark.asyncio()
async def test_call_validation_error(registry):
    result = await registry.call(ToolCallRequest("search", {}, "c2"))
    assert result.success is False
    assert "Missing required" in result.error


@pytest.mark.asyncio()
async def test_call_handler_error():
    reg = ToolRegistry()
    reg.register(_search_spec(), _exploding_handler)
    result = await reg.call(ToolCallRequest("search", {"query": "x"}))
    assert result.success is False
    assert "boom" in result.error


async def _exploding_handler(args):
    raise RuntimeError("boom")


@pytest.mark.asyncio()
async def test_call_many_concurrent():
    """三个各 sleep 0.1s 的调用，总耗时应明显小于串行 0.3s。"""
    reg = ToolRegistry()
    reg.register(_search_spec(), _slow_handler)

    import time

    start = time.monotonic()
    results = await reg.call_many(
        [
            ToolCallRequest("search", {"query": "a"}, "c1"),
            ToolCallRequest("search", {"query": "b"}, "c2"),
            ToolCallRequest("search", {"query": "c"}, "c3"),
        ],
        concurrency=3,
    )
    elapsed = time.monotonic() - start

    assert len(results) == 3
    assert all(r.success for r in results)
    assert [r.call_id for r in results] == ["c1", "c2", "c3"]
    assert elapsed < 0.25, f"calls ran serially: {elapsed:.3f}s"


async def _slow_handler(args):
    await asyncio.sleep(0.1)
    return args["query"]


@pytest.mark.asyncio()
async def test_call_many_partial_failure():
    reg = ToolRegistry()
    reg.register(_search_spec(), _sometimes_fails)

    results = await reg.call_many(
        [
            ToolCallRequest("search", {"query": "ok"}, "ok"),
            ToolCallRequest("search", {"query": "fail"}, "fail"),
        ]
    )
    assert results[0].success is True
    assert results[1].success is False


async def _sometimes_fails(args):
    if args["query"] == "fail":
        raise RuntimeError("nope")
    return "fine"


@pytest.mark.asyncio()
async def test_call_many_empty():
    reg = ToolRegistry()
    assert await reg.call_many([]) == []
