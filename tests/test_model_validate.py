"""模型 API Key 真实校验测试：各 HTTP 状态码的处理逻辑

校验接口会真的发请求（max_tokens=1），这里用 mock 覆盖各状态码分支。
"""

import json

import api.routes.models as models_mod
import httpx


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
    import httpx as httpx_mod
    monkeypatch.setattr(httpx_mod, "AsyncClient", lambda *a, **k: client)


async def test_validate_success(monkeypatch):
    client = FakeAsyncClient(FakeResponse(status_code=200, payload={"choices": []}))
    install(monkeypatch, client)

    result = await models_mod._real_validate("openai", "gpt-4o", "sk-ok", "https://api.openai.com/v1")
    assert result.valid is True
    assert "成功" in result.message
    # 应发最小请求
    assert client.requests[0]["json"]["max_tokens"] == 1


async def test_validate_401_invalid_key(monkeypatch):
    install(monkeypatch, FakeAsyncClient(
        FakeResponse(status_code=401, payload={"error": {"message": "invalid api key"}})
    ))

    result = await models_mod._real_validate("openai", "gpt-4o", "sk-bad", "https://api.openai.com/v1")
    assert result.valid is False
    assert "无效" in result.message
    assert "invalid api key" in result.message


async def test_validate_403_forbidden(monkeypatch):
    install(monkeypatch, FakeAsyncClient(FakeResponse(status_code=403, text="forbidden")))
    result = await models_mod._real_validate("openai", "gpt-4o", "sk-bad", "https://api.openai.com/v1")
    assert result.valid is False
    assert "无效" in result.message


async def test_validate_404_wrong_url_or_model(monkeypatch):
    install(monkeypatch, FakeAsyncClient(FakeResponse(status_code=404, text="model not found")))
    result = await models_mod._real_validate("openai", "wrong-model", "sk-ok", "https://api.openai.com/v1")
    assert result.valid is False
    assert "不存在" in result.message


async def test_validate_429_counts_as_valid(monkeypatch):
    """触发限流说明 key 本身有效"""
    install(monkeypatch, FakeAsyncClient(FakeResponse(status_code=429, text="rate limited")))
    result = await models_mod._real_validate("openai", "gpt-4o", "sk-ok", "https://api.openai.com/v1")
    assert result.valid is True
    assert "限流" in result.message


async def test_validate_500_generic_failure(monkeypatch):
    install(monkeypatch, FakeAsyncClient(FakeResponse(status_code=500, text="server error")))
    result = await models_mod._real_validate("openai", "gpt-4o", "sk-ok", "https://api.openai.com/v1")
    assert result.valid is False
    assert "500" in result.message


async def test_validate_timeout(monkeypatch):
    install(monkeypatch, FakeAsyncClient(raises=httpx.TimeoutException("timeout")))
    result = await models_mod._real_validate("openai", "gpt-4o", "sk-ok", "https://api.openai.com/v1")
    assert result.valid is False
    assert "超时" in result.message


async def test_validate_connection_error(monkeypatch):
    install(monkeypatch, FakeAsyncClient(raises=httpx.ConnectError("no route")))
    result = await models_mod._real_validate("openai", "gpt-4o", "sk-ok", "https://api.openai.com/v1")
    assert result.valid is False
    assert "连接失败" in result.message


async def test_validate_anthropic_uses_native_headers(monkeypatch):
    """原生 Anthropic 端点用 x-api-key 而非 Bearer"""
    client = FakeAsyncClient(FakeResponse(status_code=200, payload={"content": []}))
    install(monkeypatch, client)

    await models_mod._real_validate("anthropic", "claude-sonnet-4", "sk-ant", "https://api.anthropic.com")

    req = client.requests[0]
    assert req["url"] == "https://api.anthropic.com/v1/messages"
    assert req["headers"]["x-api-key"] == "sk-ant"
    assert "anthropic-version" in req["headers"]


async def test_validate_anthropic_relay_uses_bearer(monkeypatch):
    """中转站的 Anthropic 走 OpenAI 兼容格式"""
    client = FakeAsyncClient(FakeResponse(status_code=200, payload={"choices": []}))
    install(monkeypatch, client)

    await models_mod._real_validate("anthropic", "claude-sonnet-4", "sk-key", "https://relay.example")

    req = client.requests[0]
    assert req["url"] == "https://relay.example/v1/chat/completions"
    assert req["headers"]["Authorization"] == "Bearer sk-key"


async def test_validate_endpoint_empty_key(monkeypatch):
    """空 key 直接在入口拦截，不发请求"""
    client = FakeAsyncClient(FakeResponse(status_code=200, payload={}))
    install(monkeypatch, client)

    result = await models_mod.validate_model(models_mod.ModelValidateRequest(
        vendor="openai", model_name="gpt-4o", api_key=""
    ))
    assert result.valid is False
    assert "不能为空" in result.message
    assert client.requests == []
