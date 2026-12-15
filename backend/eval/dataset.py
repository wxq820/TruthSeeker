"""评估集加载、校验与统计。

CLI（Git Bash / PowerShell 通用）：
    python -m backend.eval.dataset --validate data/eval/hallucination_v1.json
    python -m backend.eval.dataset --stats data/eval/hallucination_v1.json
    python -m backend.eval.dataset --sample 10 --seed 42 data/eval/hallucination_v1.json
"""

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

from backend.eval.schema import (
    DIFFICULTIES,
    HALLUCINATION_TYPES,
    SEVERITIES,
    ChallengePoint,
    ConflictSample,
    EvalSample,
)

EXPECTED_VERSION = "1.0"


class DatasetError(ValueError):
    """数据集格式错误"""


def load_dataset(path: str | Path, expected_version: str = EXPECTED_VERSION) -> Tuple[str, List[EvalSample]]:
    """加载并校验幻觉检出集，返回 (version, samples)。"""
    p = Path(path)
    if not p.exists():
        raise DatasetError(f"数据集不存在: {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise DatasetError(f"JSON 解析失败: {exc}") from exc

    if not isinstance(data, dict):
        raise DatasetError("数据集顶层必须是对象")
    version = str(data.get("version", "")).strip()
    if version != expected_version:
        raise DatasetError(f"版本不匹配: 期望 {expected_version}, 实际 {version!r}")
    samples_raw = data.get("samples")
    if not isinstance(samples_raw, list) or not samples_raw:
        raise DatasetError("samples 必须是非空数组")

    samples: List[EvalSample] = []
    seen: set[str] = set()
    for idx, raw in enumerate(samples_raw):
        sample = _validate_sample(raw, idx)
        if sample.id in seen:
            raise DatasetError(f"样本 id 重复: {sample.id}")
        seen.add(sample.id)
        samples.append(sample)
    return version, samples


def _validate_sample(raw: Any, idx: int) -> EvalSample:
    if not isinstance(raw, dict):
        raise DatasetError(f"samples[{idx}] 必须是对象")
    sample = EvalSample.from_dict(raw)
    for field_name in ("id", "version", "topic", "claim", "hallucination_type"):
        if not getattr(sample, field_name):
            raise DatasetError(f"samples[{idx}] 缺少字段 {field_name}")
    if sample.version != EXPECTED_VERSION:
        raise DatasetError(f"samples[{idx}] version 不匹配: {sample.version}")
    if sample.hallucination_type not in HALLUCINATION_TYPES:
        raise DatasetError(f"samples[{idx}] 非法 hallucination_type: {sample.hallucination_type}")
    if sample.difficulty not in DIFFICULTIES:
        raise DatasetError(f"samples[{idx}] 非法 difficulty: {sample.difficulty}")
    if not sample.expected_challenge_points:
        raise DatasetError(f"samples[{idx}] expected_challenge_points 不能为空")
    for point in sample.expected_challenge_points:
        if not isinstance(point, ChallengePoint) or not point.point:
            raise DatasetError(f"samples[{idx}] 存在空的 challenge point")
        if point.severity not in SEVERITIES:
            raise DatasetError(f"samples[{idx}] 非法 severity: {point.severity}")
    return sample


def load_conflict_dataset(path: str | Path, expected_version: str = EXPECTED_VERSION) -> Tuple[str, List[ConflictSample]]:
    """加载冲突集占位骨架（E 阶段会填真实用例）。"""
    p = Path(path)
    if not p.exists():
        raise DatasetError(f"数据集不存在: {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise DatasetError(f"JSON 解析失败: {exc}") from exc
    if not isinstance(data, dict):
        raise DatasetError("数据集顶层必须是对象")
    version = str(data.get("version", "")).strip()
    if version != expected_version:
        raise DatasetError(f"版本不匹配: 期望 {expected_version}, 实际 {version!r}")
    raw_samples = data.get("samples")
    if not isinstance(raw_samples, list):
        raise DatasetError("samples 必须是数组")
    conflicts = [ConflictSample(**{k: v for k, v in item.items() if k in ConflictSample.__dataclass_fields__})
                 for item in raw_samples]
    if not conflicts:
        raise DatasetError("samples 不能为空")
    for c in conflicts:
        if not c.id or not c.topic or not c.internal_rule or not c.external_claim:
            raise DatasetError(f"冲突集样本字段不全: {c.id}")
    return version, conflicts


def dataset_stats(samples: List[EvalSample]) -> Dict[str, Any]:
    """统计数量、类型覆盖、难度分布。"""
    types: Dict[str, int] = {}
    difficulties: Dict[str, int] = {}
    for s in samples:
        types[s.hallucination_type] = types.get(s.hallucination_type, 0) + 1
        difficulties[s.difficulty] = difficulties.get(s.difficulty, 0) + 1
    return {
        "total": len(samples),
        "hallucination_types": types,
        "difficulties": difficulties,
        "type_count": len(types),
        "difficulty_count": len(difficulties),
    }


def sample_dataset(samples: List[EvalSample], n: int = 10, seed: int = 42) -> List[EvalSample]:
    """固定种子的随机抽样，供人工抽查（B2 要求抽查 20%）。"""
    if n <= 0:
        return []
    rng = random.Random(seed)
    return rng.sample(samples, min(n, len(samples)))


def _main() -> int:
    parser = argparse.ArgumentParser(description="评估集校验/统计/抽样")
    parser.add_argument("path", nargs="?", default="data/eval/hallucination_v1.json")
    parser.add_argument("--validate", action="store_true", help="校验 schema")
    parser.add_argument("--stats", action="store_true", help="输出统计（含覆盖度）")
    parser.add_argument("--sample", type=int, default=0, help="随机抽 N 条打印")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    try:
        version, samples = load_dataset(args.path)
    except DatasetError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1

    if args.validate or not (args.stats or args.sample):
        print(f"PASS: {args.path} version={version}, {len(samples)} samples")
    if args.stats:
        print(json.dumps(dataset_stats(samples), ensure_ascii=False, indent=2))
    if args.sample:
        for s in sample_dataset(samples, args.sample, args.seed):
            print(f"[{s.id}] ({s.difficulty}/{s.hallucination_type}) {s.claim}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
