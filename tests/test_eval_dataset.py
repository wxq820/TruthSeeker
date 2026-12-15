"""B1：评估集 schema、加载器、CLI 测试（全离线）。"""

import json
from pathlib import Path

import pytest

from backend.eval.dataset import (
    DatasetError,
    dataset_stats,
    load_conflict_dataset,
    load_dataset,
    sample_dataset,
)
from backend.eval.schema import ChallengePoint, EvalDimension, EvalSample

ROOT = Path(__file__).parent.parent
HAL_FILE = ROOT / "data" / "eval" / "hallucination_v1.json"
CONFLICT_FILE = ROOT / "data" / "eval" / "conflict_v1.json"


def _write(tmp_path: Path, data: dict) -> Path:
    path = tmp_path / "dataset.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def _valid_raw(**overrides) -> dict:
    raw = {
        "id": "hal_001",
        "version": "1.0",
        "topic": "主题",
        "claim": "断言",
        "hallucination_type": "fake_data",
        "expected_challenge_points": [{"point": "质疑点", "severity": "high"}],
        "difficulty": "easy",
        "generated_by": "gpt-4o-mini",
    }
    raw.update(overrides)
    return raw


def test_committed_datasets_are_valid():
    version, samples = load_dataset(HAL_FILE)
    assert version == "1.0"
    assert len(samples) >= 2
    cversion, conflicts = load_conflict_dataset(CONFLICT_FILE)
    assert cversion == "1.0"
    assert 5 <= len(conflicts) <= 10


def test_normal_load(tmp_path):
    path = _write(tmp_path, {"version": "1.0", "samples": [_valid_raw()]})
    version, samples = load_dataset(path)
    assert version == "1.0"
    assert samples[0].expected_challenge_points[0].severity == "high"


def test_version_mismatch(tmp_path):
    path = _write(tmp_path, {"version": "9.9", "samples": [_valid_raw()]})
    with pytest.raises(DatasetError, match="版本不匹配"):
        load_dataset(path)


def test_missing_fields(tmp_path):
    raw = _valid_raw()
    del raw["claim"]
    path = _write(tmp_path, {"version": "1.0", "samples": [raw]})
    with pytest.raises(DatasetError, match="缺少字段 claim"):
        load_dataset(path)


@pytest.mark.parametrize(
    "overrides,expected",
    [
        ({"hallucination_type": "unknown"}, "hallucination_type"),
        ({"difficulty": "impossible"}, "difficulty"),
        ({"expected_challenge_points": []}, "expected_challenge_points"),
        ({"expected_challenge_points": [{"point": "x", "severity": "critical"}]}, "severity"),
    ],
)
def test_invalid_enums_and_points(tmp_path, overrides, expected):
    path = _write(tmp_path, {"version": "1.0", "samples": [_valid_raw(**overrides)]})
    with pytest.raises(DatasetError, match=expected):
        load_dataset(path)


def test_duplicate_ids_rejected(tmp_path):
    path = _write(tmp_path, {"version": "1.0", "samples": [_valid_raw(), _valid_raw()]})
    with pytest.raises(DatasetError, match="id 重复"):
        load_dataset(path)


def test_bad_json_and_missing_file(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(DatasetError, match="JSON 解析失败"):
        load_dataset(bad)
    with pytest.raises(DatasetError, match="不存在"):
        load_dataset(tmp_path / "missing.json")


def test_stats_and_sampling(tmp_path):
    samples = [
        EvalSample.from_dict(_valid_raw(id=f"h{i}", difficulty=d, hallucination_type=t))
        for i, (d, t) in enumerate(
            [("easy", "fake_data"), ("medium", "fake_data"), ("hard", "unknown_entity")]
        )
    ]
    stats = dataset_stats(samples)
    assert stats["total"] == 3
    assert stats["type_count"] == 2
    assert stats["difficulty_count"] == 3
    picked = sample_dataset(samples, 2, seed=42)
    assert len(picked) == 2
    assert sample_dataset(samples, 2, seed=42) == picked  # 固定种子可复现


def test_schema_roundtrip():
    dim = EvalDimension("fact_accuracy", "事实准确性")
    assert dim.to_dict()["name"] == "fact_accuracy"
    point = ChallengePoint.from_dict({"point": "p", "severity": "low"})
    assert point.severity == "low"
    assert EvalSample.from_dict(_valid_raw()).to_dict()["id"] == "hal_001"


def test_cli_validate_and_stats():
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "-m", "backend.eval.dataset", "--validate", "--stats", str(HAL_FILE)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode == 0, result.stderr
    assert "PASS" in result.stdout
    assert '"total"' in result.stdout
