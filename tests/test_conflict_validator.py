"""E1: 冲突标注严格格式校验器测试。"""

import pytest
from rag.conflict_protocol import (
    CONFLICT_PATTERN,
    authority_of,
    count_annotations,
    format_annotation,
    list_conflicts,
    outranks,
    validate_annotation,
)

GOOD = (
    "【信息冲突】外部来源称 自增ID性能更好（来源：https://example.com/blog）；"
    "内部规范要求 API 资源标识符必须使用 UUID（来源：01-api-design:2:120:260）；"
    "本辩论以 UUID 为准，理由：公司内部规范优先"
)


def test_valid_annotation_and_fields():
    ok, ann, error = validate_annotation(GOOD)
    assert ok and error == ""
    assert ann is not None
    assert ann.external_source == "https://example.com/blog"
    assert ann.internal_source == "01-api-design:2:120:260"
    assert ann.authority == "internal"


def test_missing_field_and_format_drift_are_unannotated():
    ok, _, error = validate_annotation("我随便说说，不写标注")
    assert not ok and error == "missing_field"
    drift = GOOD.replace("；", ",")
    ok, _, error = validate_annotation(drift)
    assert not ok and error == "format_drift"
    truncated = GOOD.replace("理由：公司内部规范优先", "")
    ok, _, error = validate_annotation(truncated)
    assert not ok and error in {"format_drift", "missing_field"}


def test_unknown_authority_rejected():
    bad = GOOD.replace("公司内部规范优先", "我个人的判断")
    ok, _, error = validate_annotation(bad)
    assert not ok and error == "unknown_authority"


def test_authority_ranking_and_source_type_mapping():
    assert outranks("internal", "web")
    assert outranks("official", "web")
    assert not outranks("web", "internal")
    assert not outranks("internal", "internal")
    assert authority_of("internal") == "internal"
    assert authority_of("whatever") == "web"


def test_format_roundtrip_and_list_extraction():
    text = format_annotation("X", "https://a", "Y", "01-api-design:0:1:9", "Y", "官方文档")
    ok, ann, _ = validate_annotation(text)
    assert ok and ann is not None
    assert ann.external_claim == "X" and ann.authority == "official"
    lines = "前文\n" + text + "\n" + GOOD
    assert len(list_conflicts(lines)) == 2


def test_annotation_rate_counts_format_drift_as_unannotated():
    second = GOOD.replace("https://example.com/blog", "https://another.example/post")
    stats = count_annotations([GOOD, second, "无标注"])
    assert stats["total"] == 3
    assert stats["annotated"] == 2
    assert stats["unannotated"] == 1
    assert stats["annotation_rate"] == pytest.approx(0.6667, abs=1e-4)
    assert stats["unannotated"] == 1
    assert stats["annotation_rate"] == pytest.approx(0.6667, abs=1e-4)


def test_pattern_is_exposed_for_downstream_use():
    assert "【信息冲突】" in CONFLICT_PATTERN.pattern
