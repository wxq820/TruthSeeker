"""测试全局配置：把项目根目录和 backend 加入 sys.path"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (ROOT, os.path.join(ROOT, "backend")):
    if p not in sys.path:
        sys.path.insert(0, p)

import pytest

import db.database as db_mod
from db.database import Database


@pytest.fixture()
def tmp_db(tmp_path):
    """用临时数据库替换单例，测试结束自动清理"""
    db = Database(str(tmp_path / "test.db"))
    db_mod._db_instance = db
    yield db
    db_mod._db_instance = None
