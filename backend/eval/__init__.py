"""TruthSeeker 评估包。

子模块：
- schema / dataset：B1 评估集结构与加载器
- judge / report：B3/B4 打分与报告（待实现）
"""

from backend.eval.schema import (
    DIFFICULTIES,
    HALLUCINATION_TYPES,
    SEVERITIES,
    ChallengePoint,
    ConflictSample,
    EvalDimension,
    EvalResult,
    EvalSample,
)

__all__ = [
    "ChallengePoint",
    "ConflictSample",
    "DIFFICULTIES",
    "EvalDimension",
    "EvalResult",
    "EvalSample",
    "HALLUCINATION_TYPES",
    "SEVERITIES",
]
