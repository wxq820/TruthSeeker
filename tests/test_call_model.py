"""_call_model 多厂商适配层测试：请求构造、响应解析、错误处理

用 mock httpx 客户端覆盖各厂商分支，不需要真实 API key。
"""

import json

import api.routes.tasks as tasks_mod
import httpx
import pytest
from api.routes.tasks import _call_model


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text or (json.dumps(payload) if payload else "")

    def json(self):
        if self._payload is None:
            raise json.JSONDecodeError("Expecting value", "", 0)
        return self._payload


class FakeAsyncClient:
    """替换 httpx.AsyncClient，捕获请求并返回预设响应"""

    def __init__(self, response=None, raises=None):
        self._response = response
        self._raises = raises
        self.requests = []

    async def post(self, url, headers=None, json=None):
        self.requests.append({"url": url, "headers": headers, "json": json})
        if self._raises:
            raise self._raises
        return self._response

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


def install(monkeypatch, client):
    monkeypatch.setattr(tasks_mod.httpx if hasattr(tasks_mod, "httpx") else __import__("httpx"),
                        "AsyncClient", lambda *a, **k: client)


def make_model(vendor, **overrides):
    model = {
        "vendor": vendor,
        "model_name": "test-model",
        "api_key": "sk-test",
        "base_url": "https://api.example.com/v1",
    }
    model.update(overrides)
    return model


async def test_missing_api_key_returns_error():
    result = await _call_model(make_model("openai", api_key=""), [])
    assert result.startswith("[错误]")
    assert "API Key" in result


async def test_unsupported_vendor(monkeypatch):
    install(monkeypatch, FakeAsyncClient())
    result = await _call_model(make_model("mysteryvendor"), [])
    assert result.startswith("[错误]")
    assert "不支持的厂商" in result


# ============== OpenAI 兼容分支 ==============

@pytest.mark.parametrize("vendor", ["openai", "deepseek", "groq"])
async def test_openai_compatible_success(monkeypatch, vendor):
    client = FakeAsyncClient(FakeResponse(payload={
        "choices": [{"message": {"content": "回答内容"}}]
    }))
    install(monkeypatch, client)

    result = await _call_model(make_model(vendor), [{"role": "user", "content": "hi"}])
    assert result == "回答内容"
    assert client.requests[0]["url"] == "https://api.example.com/v1/chat/completions"
    assert client.requests[0]["headers"]["Authorization"] == "Bearer sk-test"


async def test_openai_compatible_requires_base_url(monkeypatch):
    install(monkeypatch, FakeAsyncClient())
    result = await _call_model(make_model("openai", base_url=""), [])
    assert result.startswith("[错误]")
    assert "端点" in result


async def test_openai_compatible_error_response(monkeypatch):
    install(monkeypatch, FakeAsyncClient(FakeResponse(status_code=500, text="server exploded")))
    result = await _call_model(make_model("openai"), [])
    assert result.startswith("[调用失败]")
    assert "server exploded" in result


async def test_timeout_returns_error(monkeypatch):
    install(monkeypatch, FakeAsyncClient(raises=httpx.TimeoutException("timeout")))
    result = await _call_model(make_model("openai"), [])
    assert result.startswith("[错误]")
    assert "超时" in result


async def test_non_json_response_returns_error(monkeypatch):
    """中转站返回 HTML 错误页时，应给出可读提示而非堆栈"""
    install(monkeypatch, FakeAsyncClient(FakeResponse(status_code=200, payload=None, text="<html>502</html>")))
    result = await _call_model(make_model("openai"), [])
    assert result.startswith("[错误]")


# ============== Anthropic 分支 ==============

async def test_anthropic_native_uses_x_api_key_header(monkeypatch):
    client = FakeAsyncClient(FakeResponse(payload={
        "content": [{"text": "Claude 回答"}]
    }))
    install(monkeypatch, client)

    result = await _call_model(
        make_model("anthropic", base_url=""),
        [{"role": "system", "content": "你是助手"}, {"role": "user", "content": "hi"}],
    )
    assert result == "Claude 回答"
    req = client.requests[0]
    assert req["url"] == "https://api.anthropic.com/v1/messages"
    assert req["headers"]["x-api-key"] == "sk-test"
    assert req["headers"]["anthropic-version"] == "2023-06-01"
    # system 消息应被抽出单独传递
    assert req["json"]["system"] == "你是助手"
    assert req["json"]["messages"] == [{"role": "user", "content": "hi"}]


async def test_anthropic_relay_uses_openai_compatible(monkeypatch):
    client = FakeAsyncClient(FakeResponse(payload={
        "choices": [{"message": {"content": "中转回答"}}]
    }))
    install(monkeypatch, client)

    result = await _call_model(
        make_model("claude", base_url="https://relay.example"),
        [{"role": "user", "content": "hi"}],
    )
    assert result == "中转回答"
    assert client.requests[0]["url"] == "https://relay.example/v1/chat/completions"
    assert "Authorization" in client.requests[0]["headers"]


async def test_anthropic_error_response(monkeypatch):
    install(monkeypatch, FakeAsyncClient(FakeResponse(status_code=401, text="unauthorized")))
    result = await _call_model(make_model("anthropic", base_url=""), [])
    assert result.startswith("[调用失败]")


# ============== 国内厂商分支 ==============

async def test_dashscope_success(monkeypatch):
    client = FakeAsyncClient(FakeResponse(payload={
        "choices": [{"message": {"content": "通义回答"}}]
    }))
    install(monkeypatch, client)

    result = await _call_model(make_model("dashscope"), [])
    assert result == "通义回答"
    assert client.requests[0]["url"] == (
        "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
    )


async def test_volcengine_success(monkeypatch):
    client = FakeAsyncClient(FakeResponse(payload={
        "choices": [{"message": {"content": "豆包回答"}}]
    }))
    install(monkeypatch, client)

    result = await _call_model(make_model("volcengine", base_url=""), [])
    assert result == "豆包回答"
    assert client.requests[0]["url"] == (
        "https://ark.cn-beijing.volces.com/api/v3/chat/completions"
    )


async def test_volcengine_custom_base_url(monkeypatch):
    client = FakeAsyncClient(FakeResponse(payload={
        "choices": [{"message": {"content": "ok"}}]
    }))
    install(monkeypatch, client)

    await _call_model(make_model("volcengine", base_url="https://ark.example/api/v3"), [])
    assert client.requests[0]["url"] == "https://ark.example/api/v3/chat/completions"
