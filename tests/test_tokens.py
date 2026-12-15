"""A6：Token 估算、usage 解析、计价与预算测试（不花真实 API 费用）。"""

import pytest
from core.pricing import PricingTable
from core.tokens import (
    Usage,
    calculate_cost,
    check_budget,
    estimate_messages_tokens,
    estimate_tokens,
    parse_usage,
    resolve_usage,
)


def test_estimate_tokens_chinese():
    assert estimate_tokens("你好世界") == 4


def test_estimate_tokens_english():
    assert 1 <= estimate_tokens("hello world") <= 5


def test_estimate_tokens_mixed():
    mixed = estimate_tokens("你好world")
    assert mixed == 4  # 2 CJK + 5 latin chars ≈ 2 + ceil(5/4)=2


def test_estimate_tokens_empty():
    assert estimate_tokens("") == 0


def test_estimate_messages_tokens_includes_overhead():
    msgs = [{"role": "user", "content": "你好"}, {"role": "assistant", "content": "hi"}]
    assert estimate_messages_tokens(msgs) >= estimate_tokens("你好") + estimate_tokens("hi")


def test_parse_usage_openai():
    u = parse_usage({"usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150}})
    assert u == Usage(100, 50, 150, source="api")
    assert u.is_real


def test_parse_usage_anthropic():
    u = parse_usage({"usage": {"input_tokens": 20, "output_tokens": 10}})
    assert u == Usage(20, 10, 30, source="api")


def test_parse_usage_missing_or_zero():
    assert parse_usage({}) is None
    assert parse_usage({"usage": {"prompt_tokens": 0, "completion_tokens": 0}}) is None


def test_resolve_usage_falls_back_to_estimate():
    u = resolve_usage({}, [{"content": "你好"}], "回答")
    assert not u.is_real
    assert u.total_tokens > 0


def test_calculate_cost_uses_model_price():
    cost = calculate_cost(Usage(1_000_000, 1_000_000), "gpt-4o")
    assert cost == pytest.approx(12.5)


def test_calculate_cost_default_price():
    cost = calculate_cost(Usage(1_000_000, 1_000_000), "unknown-model")
    assert cost == pytest.approx(2.0)


def test_pricing_table_configurable(tmp_path):
    path = tmp_path / "pricing.json"
    path.write_text(
        '{"default": {"input_per_million": 9, "output_per_million": 9}, "models": {}}',
        encoding="utf-8",
    )
    table = PricingTable(path)
    assert table.get_price("whatever").input_per_million == 9


def test_check_budget():
    assert check_budget(99, 100) is True
    assert check_budget(100, 100) is False
    assert check_budget(1000, 0) is True  # 0 表示不限


def test_call_model_records_real_usage(monkeypatch):
    """_call_model 应把 API usage 保存下来，供辩论调度落库。"""
    import asyncio

    import api.routes.tasks as tasks_mod
    import httpx

    class Resp:
        status_code = 200
        text = ""

        def json(self):
            return {
                "choices": [{"message": {"content": "ok"}}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15},
            }

    class Client:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, *a, **k):
            return Resp()

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: Client())
    result = asyncio.run(tasks_mod._call_model(
        {"vendor": "openai", "model_name": "gpt-4o", "api_key": None, "base_url": "https://api.openai.com/v1"}, []
    ))
    assert result == "ok"
    usage = tasks_mod.get_last_call_usage()
    assert usage == Usage(12, 3, 15, source="api")
