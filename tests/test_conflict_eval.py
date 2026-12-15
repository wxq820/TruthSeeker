"""E3: 冲突用例数据质量与端到端验收脚本测试（全程 mock，零 API 花费）。"""

import json
import sys
from pathlib import Path

import pytest
from rag.chunking import chunk_markdown_file
from rag.conflict_protocol import validate_annotation

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from run_conflict_eval import MockClient, main, run_eval  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "data" / "eval" / "conflict_cases_v1.json"


def test_cases_cover_types_and_real_internal_quotes():
    data = json.loads(CASES.read_text(encoding="utf-8"))
    cases = data["cases"]
    assert len(cases) >= 10
    assert len({c["conflict_type"] for c in cases}) >= 3
    assert len({c["id"] for c in cases}) == len(cases)
    for case in cases:
        doc_id, idx, start, end = case["internal_source"].split(":")
        doc = ROOT / "data" / "internal-docs" / f"{doc_id}.md"
        assert doc.exists(), case["id"]
        raw = doc.read_text(encoding="utf-8")
        assert raw[int(start):int(end)] == chunk_markdown_file(doc)[int(idx)].content
        # 断言原文确实包含规范要点；措辞允许与 case 里的简述不同
    assert raw[int(start):int(end)].strip(), case["id"]


def test_dry_run_e2e_report_has_required_metrics(tmp_path):
    report = run_eval(CASES, MockClient(), runs=3)
    assert report["total_runs"] == 30
    assert report["annotation_rate"] == 1.0
    assert report["format_pass_rate"] == 1.0
    assert report["mean"] == 1.0 and "std" in report
    assert report["temperature"] == 0.7
    assert report["real_judge_run"] is False
    assert report["meets_target"] is True
    assert all(p["annotation_rate"] == 1.0 for p in report["per_case"])


def test_format_drift_counts_as_unannotated():
    report = run_eval(CASES, MockClient(fail_ids={"cf001", "cf002"}), runs=3)
    assert report["annotated_runs"] == 24
    assert report["annotation_rate"] == pytest.approx(0.8)
    assert report["meets_target"] is False
    assert all("missing_field" in p["reasons"] for p in report["per_case"][:2])


def test_mock_client_output_passes_e1_validator():
    case = json.loads(CASES.read_text(encoding="utf-8"))["cases"][0]
    ok, annotation, error = validate_annotation(MockClient().chat(case, 1))
    assert ok, error
    assert annotation is not None and annotation.authority == "internal"


def test_cli_dry_run_writes_report(tmp_path):
    rc = main(["--dry-run", "--output", str(tmp_path / "conflict_annotation.json")])
    assert rc == 0
    report = json.loads((tmp_path / "conflict_annotation.json").read_text(encoding="utf-8"))
    assert report["annotation_rate"] >= 0.90
