"""测试全局配置"""

import sys
from pathlib import Path

# 确保路径可用（pytest 的 pythonpath 配置在某些情况下不生效）
_root = Path(__file__).parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))
if str(_root / "backend") not in sys.path:
    sys.path.insert(0, str(_root / "backend"))
_mcp_server_dir = _root / "mcp-servers" / "truthseeker-tools"
if str(_mcp_server_dir) not in sys.path:
    sys.path.insert(0, str(_mcp_server_dir))

import db.database as db_mod
import pytest
from db.database import Database


@pytest.fixture()
def tmp_db(tmp_path):
    """用临时数据库替换单例，测试结束自动清理"""
    db = Database(str(tmp_path / "test.db"))
    db_mod._db_instance = db
    yield db
    db_mod._db_instance = None


@pytest.fixture()
def models_env(tmp_db, tmp_path, monkeypatch):
    """隔离模型存储与落盘文件。

    models.py 的模块级 models_storage 同时被 tasks.py 引用（同一个 dict 对象），
    这里清空它即可让所有测试互不干扰；MODELS_FILE 重定向到临时目录，
    避免测试把真实模型配置写回 data/models.json。
    """
    import api.routes.models as models_mod
    import api.routes.stream_helper as stream_mod
    import api.routes.tasks as tasks_mod
    from core.crypto_storage import CryptoStorage

    monkeypatch.setattr(models_mod, "MODELS_FILE", str(tmp_path / "models.json"))
    secure = CryptoStorage(tmp_path / "models.json", tmp_path / ".secret.key")
    monkeypatch.setattr(models_mod, "_storage", secure)
    monkeypatch.setattr(stream_mod, "models_storage_crypto", secure)
    monkeypatch.setattr(tasks_mod, "models_storage_crypto", secure)
    models_mod.models_storage.clear()
    yield models_mod.models_storage
    models_mod.models_storage.clear()


@pytest.fixture()
def client(tmp_db, models_env):
    """FastAPI TestClient，绑定临时数据库与隔离的模型存储。

    models_env 已清空模型列表，因此任何触发 run_debate 的端点都不会真的
    调用外部模型 API（run_debate 在没有启用模型时直接返回）。
    """
    import main as main_mod
    from fastapi.testclient import TestClient

    with TestClient(main_mod.app) as c:
        yield c
