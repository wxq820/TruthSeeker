"""F2: Fleiss' kappa 手写实现与一致性报告测试。"""

import sys
from pathlib import Path

import pytest
from eval.agreement import agreement_report, fleiss_kappa

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from run_agreement import LABELS, build_rating_matrix, load_labels, run_agreement  # noqa: E402


def test_perfect_agreement_is_one():
    assert fleiss_kappa([[1, 1, 1], [2, 2, 2], [0, 0, 0], [1, 1, 1]], categories=3) == 1.0


def test_known_classic_example():
    # Fleiss (1971) 经典例：10 个样本 × 14 raters × 5 类别，kappa ≈ 0.210
    matrix = [
        [0,0,0,0,0,0,0,0,0,0,0,0,0,0],
        [0,0,0,0,0,0,0,0,0,0,1,1,1,1],
        [0,0,1,1,1,1,1,1,1,1,0,0,0,0],
        [0,0,0,0,1,1,1,1,1,1,1,1,1,1],
        [0,1,1,1,1,1,1,1,1,1,1,1,1,1],
        [0,1,1,1,1,1,1,1,1,1,0,0,0,0],
        [0,0,1,1,1,1,1,1,1,1,0,0,0,0],
        [0,0,0,0,0,0,0,0,0,0,1,1,1,1],
        [0,0,0,0,0,0,0,0,0,0,1,1,1,1],
        [0,0,0,0,0,0,0,0,0,0,1,1,1,1],
    ]
    k = fleiss_kappa(matrix, categories=5)
    assert 0.20 <= k <= 0.22, k


def test_disagreement_is_low():
    k = fleiss_kappa([[0, 1, 2], [1, 2, 0], [2, 0, 1], [0, 1, 2]], categories=3)
    assert k < 0.6


def test_input_validation():
    with pytest.raises(ValueError):
        fleiss_kappa([])
    with pytest.raises(ValueError):
        fleiss_kappa([[1]])
    with pytest.raises(ValueError):
        fleiss_kappa([[1, 2], [1]])
    with pytest.raises(ValueError):
        fleiss_kappa([[0, 3]], categories=3)


def test_human_labels_valid_and_report_structure():
    data = load_labels(LABELS)
    assert len(data["labels"]) == 15
    assert data["real_judge_run"] is False
    matrix = build_rating_matrix(data)
    assert all(len(row) == 4 for row in matrix.values())
    report = run_agreement(LABELS)
    assert report["n_samples"] == 15 and report["n_raters"] == 4
    assert 0 <= report["kappa"] <= 1
    assert "fallback_policy" in report and "threshold" in report


def test_agreement_report_flags_below_threshold():
    report = agreement_report({"a": [0, 1, 2], "b": [1, 2, 0], "c": [2, 0, 1]}, categories=3)
    assert report["meets_threshold"] is False
