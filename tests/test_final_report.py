"""F3: 汇总报告测试——三项指标齐全、均含 mean/std、数字来自源文件。"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_final_report import ROOT, SOURCES, build_final_report, main, render_markdown  # noqa: E402


def test_three_metrics_present_with_mean_std():
    report = build_final_report()
    for key in ("hallucination_detection", "recall_at_5", "conflict_annotation_rate"):
        assert key in report
    for stat in report["hallucination_detection"].values():
        if isinstance(stat, dict):
            assert "mean" in stat and "std" in stat
    for stat in report["recall_at_5"].values():
        if isinstance(stat, dict):
            assert "mean" in stat and "std" in stat
    for key in ("mean", "std"):
        assert key in report["conflict_annotation_rate"]


def test_numbers_match_source_reports():
    report = build_final_report()
    recall = json.loads((ROOT / SOURCES["recall"]).read_text(encoding="utf-8"))
    conflict = json.loads((ROOT / SOURCES["conflict"]).read_text(encoding="utf-8"))
    agreement = json.loads((ROOT / SOURCES["agreement"]).read_text(encoding="utf-8"))
    assert report["recall_at_5"]["best_tier"] == recall["best_tier"]
    assert report["conflict_annotation_rate"]["mean"] == conflict["annotation_rate"]
    assert report["judge_agreement"]["fleiss_kappa"] == agreement["kappa"]


def test_honest_flags_and_baseline_comparison():
    report = build_final_report()
    assert report["real_judge_run"] is False
    assert "不可作为真实模型效果结论" in report["honest_note"]
    assert report["judge_agreement"]["meets_threshold"] is False
    assert len(report["comparison"]["baseline_dimensions"]) == 3
    assert report["dataset_version"] == "1.0"
    assert "mock" in report["judge_families"]


def test_render_markdown_contains_metrics(tmp_path: Path):
    report = build_final_report()
    md = render_markdown(report)
    assert "三项指标" in md and "recall@5" in md and "冲突标注率" in md
    assert "基线对比" in md and "未达标" in md


def test_plan_verification_command(tmp_path: Path, monkeypatch):
    """执行计划里的验证命令：三项指标 key 必须存在。"""
    import subprocess

    monkeypatch.chdir(ROOT)
    code = (
        "import json; d = json.load(open('reports/final_report.json', encoding='utf-8')); "
        "assert all(k in d for k in ['hallucination_detection','recall_at_5','conflict_annotation_rate']); print('OK')"
    )
    result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert "OK" in result.stdout


def test_cli_writes_both_reports(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(ROOT)
    assert main() == 0
    assert (ROOT / "reports" / "final_report.json").exists()
    assert (ROOT / "reports" / "final_report.md").exists()
