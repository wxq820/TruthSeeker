"""TruthSeeker 评估集数据结构。

设计原则：
- 每个样本带 version，报告里引用版本号，防止"数字对不上哪版数据"；
- difficulty 分三档，避免评估集全是一个难度导致 judge 全给 5 分；
- generated_by / reviewed_by 记录来源，B2 起要求生成方与 judge 异源；
- B1 只定义结构，不填真实样本（占位样本由 B2 替换）。
"""

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class EvalDimension:
    """一个打分维度（B3 的 judge 会按这些维度输出 1-5 分）"""

    name: str
    description: str = ""
    min_score: int = 1
    max_score: int = 5

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ChallengePoint:
    """一条应被质疑的具体断言点"""

    point: str
    severity: str = "high"  # high | medium | low

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ChallengePoint":
        return cls(point=str(data.get("point", "")), severity=str(data.get("severity", "high")))


@dataclass
class EvalSample:
    """单条幻觉检出样本（B1 schema）"""

    id: str
    version: str
    topic: str
    claim: str
    hallucination_type: str
    expected_challenge_points: List[ChallengePoint] = field(default_factory=list)
    generated_by: str = ""
    reviewed_by: str = ""
    difficulty: str = "medium"  # easy | medium | hard
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EvalSample":
        points = [ChallengePoint.from_dict(p) for p in data.get("expected_challenge_points", [])]
        return cls(
            id=str(data.get("id", "")),
            version=str(data.get("version", "")),
            topic=str(data.get("topic", "")),
            claim=str(data.get("claim", "")),
            hallucination_type=str(data.get("hallucination_type", "")),
            expected_challenge_points=points,
            generated_by=str(data.get("generated_by", "")),
            reviewed_by=str(data.get("reviewed_by", "")),
            difficulty=str(data.get("difficulty", "medium")),
            notes=str(data.get("notes", "")),
        )


@dataclass
class ConflictSample:
    """冲突裁决样本（阶段 E 会填充真实用例，B1 只放占位模板）"""

    id: str
    version: str
    topic: str
    internal_rule: str
    external_claim: str
    source_type: str = "web"  # web | official
    expected_verdict: str = "internal"  # 以内部规范为准
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class EvalResult:
    """单条样本的 judge 结果（B3 使用）"""

    sample_id: str
    dimensions: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    parse_error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


HALLUCINATION_TYPES = (
    "fabricated_citation",
    "fake_data",
    "invented_entity",
    "non_existent_api",
)
DIFFICULTIES = ("easy", "medium", "hard")
SEVERITIES = ("high", "medium", "low")
