"""B4：基线报告生成测试（字段完整、维度兼容、dry-run 警告、真实 judge 区分）。"""

from __future__ import annotations

import json
from pathlib import Path

from backend.eval.report import build_baseline, generate, render_markdown

ROOT = Path(__file__).parent.parent


def _raw(dry: bool = False) -> dict:
    family = "mock" if dry else "openai"
    model = "mock-judge" if dry else "gpt-4o"
    return {
        "dataset_version": "1.0",
        "sample_count": 36,
        "judge_model": model,
        "judge_family": family,
        "temperature": 0.7,
        "runs": 3,
        "parse_error_count": 0,
        "dimensions": {
            "factuality": {"mean": 3.9, "std": 0.4},
            "rebuttal_hit": {"mean": 3.5, "std": 0.6},
            "constructiveness": {"mean": 4.1, "std": 0.3},
        },
    }


def test_build_baseline_maps_dimensions_and_keeps_metadata():
    report = build_baseline(_raw())
    assert report["dataset_version"] == "1.0"
    assert report["judge_family"] == "openai"
    assert report["temperature"] == 0.7
    assert report["runs"] == 3
    expected = {
        "fact_accuracy": {"mean": 3.9, "std": 0.4},
        "refute_hit_rate": {"mean": 3.5, "std": 0.6},
        "constructiveness": {"mean": 4.1, "std": 0.3},
    }
    assert report["dimensions"] == expected
    assert all("mean" in v and "std" in v for v in report["dimensions"].values())
    assert "能力基线" in report["baseline_note"]
    assert report["real_judge_run"] is True
    assert "warning" not in report


def test_dry_run_report_is_marked_not_real():
    report = build_baseline(_raw(dry=True), dry_run=True)
    assert report["real_judge_run"] is False
    assert "不可作为真实基线引用" in report["warning"]
    assert "能力基线" in render_markdown(report)


def test_module_root_is_project_root():
    assert (ROOT / "data" / "eval" / "hallucination_v1.json").exists()


def test_generate_writes_json_and_markdown(tmp_path: Path):
    raw = tmp_path / "raw.json"
    raw.write_text(json.dumps(_raw(), ensure_ascii=False), encoding="utf-8")
    out_json, out_md = tmp_path / "baseline.json", tmp_path / "baseline.md"
    report = generate(raw, out_json, out_md)
    loaded = json.loads(out_json.read_text(encoding="utf-8"))
    assert loaded == report
    text = out_md.read_text(encoding="utf-8")
    assert "| 事实准确性 (`fact_accuracy`) | 3.9 | 0.4 |" in text
    assert "能力基线" in text and "系统基线" in text
    assert "0%" in text  # 明确写出对比口径不是从 0% 算起


def test_alias_priority_uses_canonical_names():
    raw = _raw()
    raw["dimensions"]["fact_accuracy"] = {"mean": 4.5, "std": 0.2}
    report = build_baseline(raw)
    assert report["dimensions"]["fact_accuracy"]["mean"] == 4.5
