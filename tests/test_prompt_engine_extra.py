"""prompt_engine 补充测试：文件回退、压缩器、历史摘要、get_role_info"""


import pytest

import core.prompt_engine as pe_mod
from core.prompt_engine import PromptEngine, get_prompt_engine, reload_prompt_engine


@pytest.fixture()
def engine(tmp_db):
    pe_mod._prompt_engine = None
    eng = PromptEngine()
    yield eng
    pe_mod._prompt_engine = None


def test_build_compressor_prompt(engine):
    """压缩器模板当前无调用方，但阶段 G1 会激活，必须先保证它能构建"""
    messages = engine.build_compressor_prompt(long_context="很长的上下文")
    assert len(messages) == 1
    assert "很长的上下文" in messages[0]["content"]


def test_build_debate_summary(engine):
    responses = [
        {"role": "立论者", "model_name": "model-1", "content": "A" * 500},
        {"role": "辩驳者", "model_name": "model-2", "content": "B" * 500},
    ]
    summary = engine.build_debate_summary(responses)
    assert "共 2 条发言" in summary
    # 每条截断到 200 字
    assert summary.count("...") >= 2


def test_build_debate_summary_empty(engine):
    assert engine.build_debate_summary([]) == ""


def test_build_debate_history_empty(engine):
    assert engine.build_debate_history([]) == ""


def test_build_debate_history_without_content(engine):
    """include_content=False 时只给摘要"""
    responses = [{
        "role_display": "立论者", "model_name": "model-1",
        "content": "X" * 400, "round_num": 1, "model_index": 0,
    }]
    history = engine.build_debate_history(responses, include_content=False)
    assert "..." in history
    assert len(history) < 500


def test_get_role_info(engine):
    info = engine.get_role_info("initiator")
    assert info is not None
    assert info["prompt_template"]


def test_get_role_info_unknown_role(engine):
    assert engine.get_role_info("nope") is None


def test_reload_picks_up_db_changes(engine, tmp_db):
    tmp_db.save_prompt("initiator", "initiator", "改名了", "描述", "新模板")
    engine.reload()
    assert engine.role_templates["initiator"]["prompt_template"] == "新模板"
    assert engine.role_templates["initiator"]["name"] == "改名了"


def test_singleton_get_prompt_engine(tmp_db):
    pe_mod._prompt_engine = None
    e1 = get_prompt_engine()
    e2 = get_prompt_engine()
    assert e1 is e2


def test_reload_prompt_engine_creates_new_instance(tmp_db):
    pe_mod._prompt_engine = None
    e1 = get_prompt_engine()
    e2 = reload_prompt_engine()
    assert e1 is not e2


def test_falls_back_to_file_when_db_unavailable(tmp_db, monkeypatch):
    """数据库不可用时应回退到仓库内的 config/role_prompts.json，
    保证提示词系统不整体失效（真实回退路径，用真实配置文件验证）"""
    import db.database as db_mod

    def boom(*args, **kwargs):
        raise RuntimeError("数据库炸了")

    monkeypatch.setattr(db_mod, "get_db", boom)

    eng = PromptEngine()
    # 配置文件里定义了四个角色
    assert {"initiator", "evolver", "validator", "compressor"} <= set(eng.role_templates)
    assert eng.role_templates["initiator"]["prompt_template"]


def test_file_fallback_missing_file_is_graceful(tmp_db, monkeypatch):
    """配置文件也不存在时应降级为空字典，不抛异常"""
    import db.database as db_mod

    def boom(*args, **kwargs):
        raise RuntimeError("数据库炸了")

    monkeypatch.setattr(db_mod, "get_db", boom)
    monkeypatch.setattr(pe_mod.Path, "exists", lambda self: False)

    eng = PromptEngine()
    assert eng.role_templates == {}


def test_update_role_prompt_survives_db_failure(engine, tmp_db, monkeypatch):
    """DB 写入失败时返回 False 而不是抛异常"""
    import db.database as db_mod

    def boom(*args, **kwargs):
        raise RuntimeError("数据库炸了")

    monkeypatch.setattr(db_mod, "get_db", boom)
    assert engine.update_role_prompt("initiator", "x") is False
