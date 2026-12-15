"""E1: 信息冲突标注的权威级定义、严格格式与校验器。

标注格式（一行一条，字段顺序固定）：
    【信息冲突】外部来源称 X（来源：<url/doc>）；
                内部规范要求 Y（来源：<doc>:<paragraph_id>）；
                本辩论以 Y 为准，理由：<权威级>

`paragraph_id` 兼容 D5 的 `doc_id:chunk_index:start_char:end_char`。
格式飘移一律记为「未标注」，不参与达标率分子。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

AUTHORITY_INTERNAL = "internal"
AUTHORITY_OFFICIAL = "official"
AUTHORITY_WEB = "web"

# 权威级从高到低。理由字段必须引用其中一个级别（中英文别名均可）。
AUTHORITY_RANK: Dict[str, int] = {
    AUTHORITY_INTERNAL: 3,
    "公司内部规范": 3,
    AUTHORITY_OFFICIAL: 2,
    "官方文档": 2,
    AUTHORITY_WEB: 1,
    "公开网络信息": 1,
}

_SOURCE = r"[^（）;；\n]+"
# 用紧凑的单行格式做严格匹配；换行/多余分号视为格式飘移。
CONFLICT_PATTERN = re.compile(
    r"【信息冲突】"
    rf"外部来源称\s*(?P<external_claim>.+?)（来源：(?P<external_source>{_SOURCE})）；"
    rf"内部规范要求\s*(?P<internal_claim>.+?)（来源：(?P<internal_source>{_SOURCE})）；"
    rf"本辩论以\s*(?P<chosen>.+?)\s*为准，理由：(?P<reason>[^\n]+)"
)


@dataclass(frozen=True)
class ConflictAnnotation:
    """一条通过严格校验的冲突标注。"""

    external_claim: str
    external_source: str
    internal_claim: str
    internal_source: str
    chosen: str
    reason: str
    authority: str


def _classify_reason(reason: str) -> Optional[str]:
    text = reason.strip()
    if "公司内部规范" in text or AUTHORITY_INTERNAL in text:
        return AUTHORITY_INTERNAL
    if "官方文档" in text or AUTHORITY_OFFICIAL in text:
        return AUTHORITY_OFFICIAL
    if "公开网络信息" in text or AUTHORITY_WEB in text:
        return AUTHORITY_WEB
    return None


def validate_annotation(text: str) -> Tuple[bool, Optional[ConflictAnnotation], str]:
    """严格校验单条标注。

    返回 ``(ok, annotation, error)``；失败时 ``annotation`` 为 None，
    ``error`` 给出可机读的失败原因（missing_field / format_drift / unknown_authority）。
    """
    if "【信息冲突】" not in text:
        return False, None, "missing_field"
    match = CONFLICT_PATTERN.search(text)
    if not match:
        return False, None, "format_drift"
    groups = {k: (v or "").strip() for k, v in match.groupdict().items()}
    if not all(groups.values()):
        return False, None, "missing_field"
    authority = _classify_reason(groups["reason"])
    if authority is None:
        return False, None, "unknown_authority"
    annotation = ConflictAnnotation(
        external_claim=groups["external_claim"],
        external_source=groups["external_source"],
        internal_claim=groups["internal_claim"],
        internal_source=groups["internal_source"],
        chosen=groups["chosen"],
        reason=groups["reason"],
        authority=authority,
    )
    return True, annotation, ""


def count_annotations(texts: Sequence[str]) -> Dict[str, int | float]:
    """统计标注率：格式飘移/缺字段均计入未标注。"""
    total = len(texts)
    valid = sum(1 for t in texts if validate_annotation(t)[0])
    return {
        "total": total,
        "annotated": valid,
        "unannotated": total - valid,
        "annotation_rate": round(valid / total, 4) if total else 0.0,
    }


def authority_of(source_type: str) -> str:
    """source_type → 权威级别（未知一律视为公开网络信息，最低级）。"""
    return source_type if source_type in (AUTHORITY_INTERNAL, AUTHORITY_OFFICIAL, AUTHORITY_WEB) else AUTHORITY_WEB


def outranks(high: str, low: str) -> bool:
    """high 的权威级是否严格高于 low（同级别返回 False，需人工判断）。"""
    return AUTHORITY_RANK.get(high, 1) > AUTHORITY_RANK.get(low, 1)


def format_annotation(
    external_claim: str,
    external_source: str,
    internal_claim: str,
    internal_source: str,
    chosen: str,
    reason: str,
) -> str:
    """按严格格式生成标注，便于提示词 few-shot 与测试构造。"""
    return (
        f"【信息冲突】外部来源称 {external_claim}（来源：{external_source}）；"
        f"内部规范要求 {internal_claim}（来源：{internal_source}）；"
        f"本辩论以 {chosen} 为准，理由：{reason}"
    )


def list_conflicts(text: str) -> List[ConflictAnnotation]:
    """从多段发言中提取所有有效标注；未标注段落被忽略。"""
    found: List[ConflictAnnotation] = []
    for line in text.splitlines():
        ok, annotation, _ = validate_annotation(line)
        if ok and annotation is not None:
            found.append(annotation)
    return found
