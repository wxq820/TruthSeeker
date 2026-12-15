"""模型管理 API 测试：CRUD、排序、启用切换、endpoint 拼接、校验"""

import api.routes.models as models_mod
import pytest


@pytest.fixture()
def model_factory(models_env):
    """创建一个模型的快捷方式"""
    def _make(model_id="m1", **overrides):
        record = {
            "id": model_id,
            "vendor": "openai",
            "model_name": "gpt-4o",
            "api_key": "sk-test",
            "base_url": "https://api.openai.com/v1",
            "enable": True,
            "sort_index": 0,
            "display_name": None,
        }
        record.update(overrides)
        models_env[model_id] = record
        return record
    return _make


def test_list_models_sorted_by_sort_index(client, model_factory):
    model_factory("m2", sort_index=2)
    model_factory("m1", sort_index=1)

    models = client.get("/api/models").json()
    assert [m["id"] for m in models] == ["m1", "m2"]


def test_list_models_sorted_by_id_on_tie(client, model_factory):
    """sort_index 相同时按 id 排序，保证顺序稳定"""
    model_factory("m2", sort_index=1)
    model_factory("m1", sort_index=1)

    models = client.get("/api/models").json()
    assert [m["id"] for m in models] == ["m1", "m2"]


def test_list_enabled_models_filters_disabled(client, model_factory):
    model_factory("m1", enable=True)
    model_factory("m2", enable=False)

    models = client.get("/api/models/enabled").json()
    assert [m["id"] for m in models] == ["m1"]


def test_get_model(client, model_factory):
    model_factory("m1")
    resp = client.get("/api/models/m1")
    assert resp.status_code == 200
    assert resp.json()["model_name"] == "gpt-4o"


def test_get_model_not_found(client):
    resp = client.get("/api/models/nonexistent")
    assert resp.status_code == 404


def test_create_model(client):
    resp = client.post("/api/models", json={
        "vendor": "deepseek",
        "model_name": "deepseek-chat",
        "api_key": "sk-new",
        "base_url": "https://api.deepseek.com/v1",
        "enable": True,
        "sort_index": 9,
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"].startswith("model_")
    assert body["vendor"] == "deepseek"


def test_create_model_persists_to_file(client, tmp_path):
    """创建后应写盘，重启不丢；key 必须加密落盘。"""
    client.post("/api/models", json={
        "vendor": "openai", "model_name": "gpt-4o", "api_key": "sk-secret-value", "sort_index": 1,
    })
    models_file = tmp_path / "models.json"
    assert models_file.exists()

    import json
    saved = json.loads(models_file.read_text(encoding="utf-8"))
    assert len(saved) == 1
    assert "sk-secret-value" not in models_file.read_text(encoding="utf-8")
    assert list(saved.values())[0]["api_key"].startswith("enc:")


def test_response_never_leaks_api_key(client):
    """GET/POST/PUT 响应不得回显 key 明文或密文，只给指纹。"""
    created = client.post("/api/models", json={
        "vendor": "openai", "model_name": "gpt-4o", "api_key": "sk-secret-value",
    }).json()
    assert "api_key" not in created
    assert created["api_key_configured"] is True
    assert created["api_key_fingerprint"].startswith("sha256:")
    assert client.get("/api/models").json()[0]["api_key_configured"] is True
    assert "api_key" not in client.get("/api/models").json()[0]


def test_update_model_partial_fields(client, model_factory):
    model_factory("m1")
    resp = client.put("/api/models/m1", json={"display_name": "主力模型"})
    assert resp.status_code == 200
    body = resp.json()
    # 未提供的字段保持不变
    assert body["display_name"] == "主力模型"
    assert body["model_name"] == "gpt-4o"
    assert body["enable"] is True


def test_update_model_blank_display_name_becomes_none(client, model_factory):
    model_factory("m1", display_name="旧名")
    resp = client.put("/api/models/m1", json={"display_name": "   "})
    assert resp.json()["display_name"] is None


def test_update_model_not_found(client):
    resp = client.put("/api/models/nonexistent", json={"model_name": "x"})
    assert resp.status_code == 404


def test_delete_model(client, models_env, model_factory):
    model_factory("m1")
    resp = client.delete("/api/models/m1")
    assert resp.status_code == 200
    assert "m1" not in models_env


def test_delete_model_not_found(client):
    resp = client.delete("/api/models/nonexistent")
    assert resp.status_code == 404


def test_reorder_models(client, model_factory):
    model_factory("m1", sort_index=1)
    model_factory("m2", sort_index=2)

    resp = client.post("/api/models/reorder", json={
        "order": [{"id": "m1", "sort_index": 5}, {"id": "m2", "sort_index": 1}]
    })
    assert resp.status_code == 200
    body = resp.json()
    assert [m["id"] for m in body] == ["m2", "m1"]


def test_reorder_rejects_unknown_id(client, model_factory):
    model_factory("m1")
    resp = client.post("/api/models/reorder", json={
        "order": [{"id": "m1", "sort_index": 1}, {"id": "ghost", "sort_index": 2}]
    })
    assert resp.status_code == 404


def test_reorder_rejects_non_list(client):
    resp = client.post("/api/models/reorder", json={"order": "not-a-list"})
    assert resp.status_code == 400


def test_reorder_is_atomic_on_invalid_id(client, models_env, model_factory):
    """校验失败时不应部分应用"""
    model_factory("m1", sort_index=1)
    model_factory("m2", sort_index=2)

    client.post("/api/models/reorder", json={
        "order": [{"id": "m1", "sort_index": 9}, {"id": "ghost", "sort_index": 1}]
    })
    # m1 的 sort_index 不该被改动
    assert models_env["m1"]["sort_index"] == 1


def test_toggle_model(client, models_env, model_factory):
    model_factory("m1", enable=True)
    resp = client.post("/api/models/m1/toggle")
    assert resp.status_code == 200
    assert resp.json()["enable"] is False
    assert models_env["m1"]["enable"] is False


def test_toggle_model_not_found(client):
    resp = client.post("/api/models/nonexistent/toggle")
    assert resp.status_code == 404


def test_validate_rejects_empty_key(client):
    resp = client.post("/api/models/validate", json={
        "vendor": "openai", "model_name": "gpt-4o", "api_key": "",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["valid"] is False
    assert "不能为空" in body["message"]


@pytest.mark.parametrize(
    "vendor,base_url,expected_url,expected_compat",
    [
        ("openai", "https://api.openai.com/v1", "https://api.openai.com/v1/chat/completions", True),
        ("openai", None, "https://api.openai.com/v1/chat/completions", True),
        ("openai", "https://relay.example", "https://relay.example/v1/chat/completions", True),
        ("deepseek", "https://api.deepseek.com/v1", "https://api.deepseek.com/v1/chat/completions", True),
        ("groq", "https://api.groq.com/openai/v1", "https://api.groq.com/openai/v1/chat/completions", True),
        ("claude", "https://api.anthropic.com", "https://api.anthropic.com/v1/messages", False),
        ("anthropic", "https://api.anthropic.com", "https://api.anthropic.com/v1/messages", False),
        ("anthropic", "https://relay.example", "https://relay.example/v1/chat/completions", True),
        ("dashscope", None, "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions", True),
        ("ali", None, "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions", True),
        ("volcengine", None, "https://ark.cn-beijing.volces.com/api/v3/chat/completions", True),
        ("douyin", None, "https://ark.cn-beijing.volces.com/api/v3/chat/completions", True),
    ],
)
def test_build_chat_endpoint(vendor, base_url, expected_url, expected_compat):
    """各家厂商的端点拼接规则"""
    url, is_compat = models_mod._build_chat_endpoint(vendor, base_url)
    assert url == expected_url
    assert is_compat is expected_compat


def test_build_chat_endpoint_trailing_slash(client):
    url, _ = models_mod._build_chat_endpoint("openai", "https://api.openai.com/v1/")
    assert url == "https://api.openai.com/v1/chat/completions"


def test_vendor_models_unsupported_vendor(client):
    resp = client.post("/api/models/vendor-models", json={
        "vendor": "notavendor", "api_key": "k",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is False
    assert "不支持的厂商" in body["error"]


def test_vendor_models_custom_requires_base_url(client):
    resp = client.post("/api/models/vendor-models", json={
        "vendor": "custom", "api_key": "k",
    })
    body = resp.json()
    assert body["success"] is True
    assert body["models"] == []
    assert "API 端点" in body["error"]


def test_import_models_stub(client):
    """CC-Switch 导入尚未实现，端点应返回明确的占位信息"""
    resp = client.post("/api/models/import")
    assert resp.status_code == 200
    assert resp.json()["success"] is True
    assert "not implemented" in resp.json()["message"]
