"""prompt_engine 单元测试：角色 prompt 构建、模板渲染、DB 持久化"""

import pytest

import core.prompt_engine as pe_mod
from core.prompt_engine import PromptEngine


@pytest.fixture()
def engine(tmp_db):
    pe_mod._prompt_engine = None
    engine = PromptEngine()
    yield engine
    pe_mod._prompt_engine = None


def test_loads_default_roles_from_db(engine):
    assert set(engine.role_templates.keys()) >= {"initiator", "evolver", "validator"}
    for role in ("initiator", "evolver", "validator"):
        assert engine.role_templates[role]["prompt_template"]


def test_build_initiator_prompt(engine):
    messages = engine.build_initiator_prompt(user_requirement="AI 会取代程序员吗")
    assert len(messages) == 1
    assert messages[0]["role"] == "user"
    assert "AI 会取代程序员吗" in messages[0]["content"]


def test_build_initiator_prompt_with_history(engine):
    messages = engine.build_initiator_prompt(
        user_requirement="辩题", context_history="上一段上下文"
    )
    assert "上一段上下文" in messages[0]["content"]


def test_build_evolver_prompt(engine):
    messages = engine.build_evolver_prompt(
        user_requirement="辩题",
        previous_role="立论者",
        previous_response="我方认为",
        user_intervention="请聚焦事实核查",
    )
    content = messages[0]["content"]
    assert "我方认为" in content
    assert "请聚焦事实核查" in content


def test_build_evolver_prompt_without_intervention(engine):
    messages = engine.build_evolver_prompt(
        user_requirement="辩题",
        previous_role="立论者",
        previous_response="上一轮发言",
    )
    assert "【用户追加意见】" not in messages[0]["content"]


def test_build_validator_prompt(engine):
    messages = engine.build_validator_prompt(
        user_requirement="辩题",
        debate_history="1. [立论者] model-1: 观点A",
    )
    assert "观点A" in messages[0]["content"]


def test_build_debate_history(engine):
    responses = [
        {"role_display": "立论者", "model_name": "model-1", "content": "观点A", "round_num": 1, "model_index": 0},
        {"role_display": "审查进化者", "model_name": "model-2", "content": "质疑B", "round_num": 1, "model_index": 1},
    ]
    history = engine.build_debate_history(responses)
    assert "【第1轮 · 模型1 · 立论者】" in history and "观点A" in history
    assert "【第1轮 · 模型2 · 审查进化者】" in history and "质疑B" in history


def test_update_role_prompt_persists_to_db(engine, tmp_db):
    ok = engine.update_role_prompt("initiator", "全新模板内容")
    assert ok

    engine.reload()
    assert engine.role_templates["initiator"]["prompt_template"] == "全新模板内容"


def test_update_role_prompt_unknown_role(engine):
    assert engine.update_role_prompt("not_a_role", "x") is False
