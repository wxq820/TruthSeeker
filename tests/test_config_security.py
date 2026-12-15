"""A5：配置加载与密钥治理测试。"""


import api.routes.tasks as tasks_mod
from core.config import Settings, settings
from core.crypto_storage import CryptoStorage, resolve_api_key


def test_settings_env_priority(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-from-env")
    assert settings.OPENAI_API_KEY == "sk-from-env"


def test_settings_defaults(monkeypatch):
    monkeypatch.delenv("SEARCH_BACKEND", raising=False)
    monkeypatch.delenv("MAX_TOKEN_THRESHOLD", raising=False)
    assert settings.SEARCH_BACKEND == "mock"
    assert settings.MAX_TOKEN_THRESHOLD == 150000


def test_settings_optional_search_key_can_be_empty(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    assert settings.TAVILY_API_KEY is None


def test_settings_invalid_int_falls_back(monkeypatch):
    monkeypatch.setenv("MAX_TOKEN_THRESHOLD", "not-a-number")
    assert Settings._get_int("MAX_TOKEN_THRESHOLD", 150000) == 150000


def test_crypto_roundtrip_and_tamper(tmp_path):
    storage = CryptoStorage(tmp_path / "models.json", tmp_path / ".secret.key")
    token = storage.encrypt("sk-very-secret")
    assert "sk-very-secret" not in token
    assert storage.decrypt(token) == "sk-very-secret"
    assert storage.decrypt("enc:garbage") is None
    assert storage.decrypt(None) is None


def test_crypto_storage_persists_encrypted_file(tmp_path):
    storage = CryptoStorage(tmp_path / "models.json", tmp_path / ".secret.key")
    storage.save({"m1": {"api_key": storage.encrypt("sk-hidden"), "vendor": "openai"}})
    assert "sk-hidden" not in (tmp_path / "models.json").read_text(encoding="utf-8")
    reloaded = CryptoStorage(tmp_path / "models.json", tmp_path / ".secret.key")
    assert reloaded.decrypt(reloaded.load()["m1"]["api_key"]) == "sk-hidden"


def test_resolve_api_key_saved_then_env(tmp_path, monkeypatch):
    storage = CryptoStorage(tmp_path / "models.json", tmp_path / ".secret.key")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-env")
    assert resolve_api_key({"vendor": "OpenAI", "api_key": None}, storage) == "sk-env"
    assert resolve_api_key({"vendor": "OpenAI", "api_key": storage.encrypt("sk-saved")}, storage) == "sk-saved"


def test_resolve_api_key_custom_env_name(tmp_path, monkeypatch):
    storage = CryptoStorage(tmp_path / "models.json", tmp_path / ".secret.key")
    monkeypatch.setenv("MY_RELAY_KEY", "sk-relay")
    assert resolve_api_key({"vendor": "Custom", "api_key_env": "MY_RELAY_KEY"}, storage) == "sk-relay"


def test_call_model_uses_resolved_env_key(monkeypatch, models_env):
    """模型调用时，api_key 为空但环境变量有 key，应发出 Bearer 头。"""
    import httpx

    monkeypatch.setenv("OPENAI_API_KEY", "sk-env-for-call")

    class Resp:
        status_code = 200
        text = ""

        def json(self):
            return {"choices": [{"message": {"content": "ok"}}]}

    class Client:
        def __init__(self, *a, **k):
            self.headers = None

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, headers=None, json=None):
            self.headers = headers
            return Resp()

    client = Client()
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: client)
    import asyncio

    result = asyncio.run(tasks_mod._call_model({"vendor": "openai", "model_name": "gpt-4o", "api_key": None, "base_url": "https://api.openai.com/v1"}, []))
    assert result == "ok"
    assert client.headers["Authorization"] == "Bearer sk-env-for-call"


def test_dotenv_file_not_tracked():
    """回归保护：.gitignore 必须排除 .env 与 data/models.json。"""
    from pathlib import Path

    root = Path(__file__).parent.parent
    gitignore = (root / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore
    assert "data/models.json" in gitignore
