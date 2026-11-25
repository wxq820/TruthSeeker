"""vendor-models 接口测试：各厂商模型列表拉取与降级

用 mock httpx 覆盖各家分支，不需要真实 API key。
"""

import json

import api.routes.models as models_mod
import httpx
import pytest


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
        self.urls = []

    async def get(self, url, headers=None):
        self.urls.append(url)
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


@pytest.fixture()
def mp(monkeypatch):
    return monkeypatch


def _install(mp, client):
    import httpx as httpx_mod
    mp.setattr(httpx_mod, "AsyncClient", lambda *a, **k: client)


async def test_openai_official_filters_models(mp):
    fake_client = FakeAsyncClient(response=FakeResponse(payload={
        "data": [{"id": "gpt-4o"}, {"id": "text-embedding-3-small"}, {"id": "gpt-4o-mini"}]
    }))
    _install(mp, fake_client)

    resp = await models_mod.get_vendor_models(models_mod.VendorModelsRequest(
        vendor="openai", api_key="k", base_url="https://api.openai.com"
    ))
    body = resp.model_dump()
    assert body["success"] is True
    assert "gpt-4o" in body["models"]
    assert "text-embedding-3-small" not in body["models"]


async def test_openai_official_non_200_falls_back_to_known(mp):
    fake_client = FakeAsyncClient(response=FakeResponse(status_code=500, text="err"))
    _install(mp, fake_client)

    resp = await models_mod.get_vendor_models(models_mod.VendorModelsRequest(
        vendor="openai", api_key="k", base_url="https://api.openai.com"
    ))
    body = resp.model_dump()
    assert body["success"] is True
    assert "gpt-4o" in body["models"]
    assert "500" in body["error"]


async def test_openai_custom_proxy_tries_multiple_endpoints(mp):
    """中转站端点不确定时依次尝试多个路径"""
    class MultiEndpointClient(FakeAsyncClient):
        async def get(self, url, headers=None):
            self.urls.append(url)
            if url.endswith("/v1/models"):
                return FakeResponse(payload={"data": [{"id": "relay-model"}]})
            return FakeResponse(status_code=404, text="nope")

    fake_client = MultiEndpointClient()
    _install(mp, fake_client)

    resp = await models_mod.get_vendor_models(models_mod.VendorModelsRequest(
        vendor="openai", api_key="k", base_url="https://relay.example"
    ))
    body = resp.model_dump()
    assert body["success"] is True
    assert body["models"] == ["relay-model"]
    assert fake_client.urls[0].endswith("/v1/models")


async def test_openai_custom_proxy_all_endpoints_fail(mp):
    fake_client = FakeAsyncClient(response=FakeResponse(status_code=404, text="nope"))
    _install(mp, fake_client)

    resp = await models_mod.get_vendor_models(models_mod.VendorModelsRequest(
        vendor="openai", api_key="k", base_url="https://relay.example"
    ))
    body = resp.model_dump()
    assert body["success"] is False
    assert body["models"] == []


async def test_anthropic_has_no_public_list(mp):
    """Anthropic 无公开模型列表端点，返回已知模型 + 说明"""
    fake_client = FakeAsyncClient(response=FakeResponse(status_code=404, text="nope"))
    _install(mp, fake_client)

    resp = await models_mod.get_vendor_models(models_mod.VendorModelsRequest(
        vendor="anthropic", api_key="k", base_url="https://api.anthropic.com"
    ))
    body = resp.model_dump()
    assert body["success"] is True
    assert any("claude" in m for m in body["models"])


async def test_dashscope_success(mp):
    fake_client = FakeAsyncClient(response=FakeResponse(payload={"data": [{"id": "qwen-plus"}]}))
    _install(mp, fake_client)

    resp = await models_mod.get_vendor_models(models_mod.VendorModelsRequest(
        vendor="dashscope", api_key="k"
    ))
    body = resp.model_dump()
    assert body["success"] is True
    assert body["models"] == ["qwen-plus"]


async def test_dashscope_network_error_falls_back(mp):
    fake_client = FakeAsyncClient(raises=httpx.ConnectError("no network"))
    _install(mp, fake_client)

    resp = await models_mod.get_vendor_models(models_mod.VendorModelsRequest(
        vendor="dashscope", api_key="k"
    ))
    body = resp.model_dump()
    assert body["success"] is True
    assert any("qwen" in m for m in body["models"])


async def test_deepseek_success(mp):
    fake_client = FakeAsyncClient(response=FakeResponse(payload={"data": [{"id": "deepseek-chat"}]}))
    _install(mp, fake_client)

    resp = await models_mod.get_vendor_models(models_mod.VendorModelsRequest(
        vendor="deepseek", api_key="k"
    ))
    assert resp.models == ["deepseek-chat"]


async def test_groq_success(mp):
    fake_client = FakeAsyncClient(response=FakeResponse(payload={"data": [{"id": "llama-3.3-70b-versatile"}]}))
    _install(mp, fake_client)

    resp = await models_mod.get_vendor_models(models_mod.VendorModelsRequest(
        vendor="groq", api_key="k"
    ))
    assert resp.models == ["llama-3.3-70b-versatile"]


async def test_volcengine_success(mp):
    fake_client = FakeAsyncClient(response=FakeResponse(payload={"data": [{"id": "doubao-pro-32k"}]}))
    _install(mp, fake_client)

    resp = await models_mod.get_vendor_models(models_mod.VendorModelsRequest(
        vendor="volcengine", api_key="k"
    ))
    assert resp.models == ["doubao-pro-32k"]


async def test_custom_vendor_reads_models_key(mp):
    """自定义中转站可能返回 models 字段而非 data 字段"""
    fake_client = FakeAsyncClient(response=FakeResponse(payload={"models": ["a", "b"]}))
    _install(mp, fake_client)

    resp = await models_mod.get_vendor_models(models_mod.VendorModelsRequest(
        vendor="custom", api_key="k", base_url="https://relay.example"
    ))
    body = resp.model_dump()
    assert body["success"] is True
    assert body["models"] == ["a", "b"]


async def test_custom_vendor_all_endpoints_fail(mp):
    fake_client = FakeAsyncClient(response=FakeResponse(status_code=404, text="nope"))
    _install(mp, fake_client)

    resp = await models_mod.get_vendor_models(models_mod.VendorModelsRequest(
        vendor="custom", api_key="k", base_url="https://relay.example"
    ))
    body = resp.model_dump()
    assert body["success"] is False
    assert "无法访问" in body["error"]


async def test_custom_vendor_timeout(mp):
    class TimeoutClient(FakeAsyncClient):
        async def get(self, url, headers=None):
            self.urls.append(url)
            raise httpx.TimeoutException("timeout")

    fake_client = TimeoutClient()
    _install(mp, fake_client)

    resp = await models_mod.get_vendor_models(models_mod.VendorModelsRequest(
        vendor="custom", api_key="k", base_url="https://relay.example"
    ))
    body = resp.model_dump()
    assert body["success"] is False
    assert "超时" in body["error"]
