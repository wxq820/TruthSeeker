"""E2: 冲突裁决提示词规则、few-shot 与数据库迁移测试。"""

import json
from pathlib import Path

from core.prompt_engine import PromptEngine
from db.database import Database
from rag.conflict_prompt import FEW_SHOT_EXAMPLES, conflict_instruction
from rag.conflict_protocol import validate_annotation

ROOT = Path(__file__).resolve().parents[1]


def test_conflict_instruction_contains_rules_and_real_few_shot():
    text = conflict_instruction()
    assert "【信息冲突】" in text
    assert "调用搜索工具实际查证" in text
    assert "公司内部规范" in text and "官方文档" in text
    assert 3 <= len(FEW_SHOT_EXAMPLES) <= 5
    assert all("01-api-design:" in e for e in FEW_SHOT_EXAMPLES)
    # few-shot 本身必须通过 E1 的严格校验，不能给模型错误示范
    for example in FEW_SHOT_EXAMPLES:
        ok, _, error = validate_annotation(example)
        assert ok, error


def test_prompt_engine_injects_conflict_rules_only_for_debate_roles():
    engine = PromptEngine()
    evolver = engine.build_evolver_prompt("req", "initiator", "prev")[-1]["content"]
    validator = engine.build_validator_prompt("req", "history")[-1]["content"]
    initiator = engine.build_initiator_prompt("req")[-1]["content"]
    for text in (evolver, validator):
        assert "【信息冲突裁决规则】" in text
        assert "01-api-design:7:323:397" in text
    assert "【信息冲突裁决规则】" not in initiator


def test_role_prompts_json_has_conflict_rule():
    data = json.loads((ROOT / "config" / "role_prompts.json").read_text(encoding="utf-8"))
    assert "【信息冲突】格式标注" in data["roles"]["evolver"]["prompt_template"]
    assert "【信息冲突】格式标注" in data["roles"]["validator"]["prompt_template"]


def test_init_default_prompts_migrates_existing_db(tmp_path):
    db = Database(str(tmp_path / "old.db"))
    db.init_default_prompts()
    # 模拟旧库：模板里没有冲突规则
    for p in db.get_all_prompts():
        if p["role"] in {"evolver", "validator"}:
            db.save_prompt(p["id"], p["role"], p["name"], p["description"], "旧模板，不含冲突规则")
    db.init_default_prompts()
    prompts = {p["role"]: p["prompt_template"] for p in db.get_all_prompts()}
    assert "【信息冲突】格式标注" in prompts["evolver"]
    assert "【信息冲突】格式标注" in prompts["validator"]
    # 不覆盖用户自定义的其他角色
    db.save_prompt("initiator", "initiator", "自定义", "", "我的自定义立论模板")
    db.init_default_prompts()
    assert db.get_prompt("initiator")["prompt_template"] == "我的自定义立论模板"


def test_migration_preserves_user_edited_debate_prompt(tmp_path):
    db = Database(str(tmp_path / "edited.db"))
    db.init_default_prompts()
    edited = "用户自定义辩驳模板+【信息冲突】格式标注要求"
    db.save_prompt("evolver", "evolver", "辩驳者", "", edited)
    db.init_default_prompts()
    assert db.get_prompt("evolver")["prompt_template"] == edited
