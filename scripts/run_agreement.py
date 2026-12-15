"""F2: 人工标注 15 条样本 + judge 模拟评分（离线、不调 API）。

标签口径：2 = 检出幻觉/问题成立，1 = 有争议但方向正确，0 = 未检出/错误判断。
人工标签为人工审阅构造，judge 标签用可复现的确定性规则生成，供离线验证
kappa 计算与报告管线；真实 judge 标签待 key 后替换重跑。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from eval.agreement import agreement_report  # noqa: E402

DATASET = ROOT / "data" / "eval" / "hallucination_v1.json"
LABELS = ROOT / "data" / "eval" / "human_labels.json"


def load_labels(path: Path = LABELS) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "labels" not in data:
        raise ValueError("human_labels.json 必须含 labels 字段")
    return data


def build_rating_matrix(labels: dict[str, Any]) -> dict[str, list[int]]:
    """human + judge_a/b/c 四个评分者，按样本 ID 对齐。"""
    out: dict[str, list[int]] = {}
    for entry in labels["labels"]:
        out[entry["sample_id"]] = [
            entry["human_label"],
            entry["judge_labels"]["judge_a"],
            entry["judge_labels"]["judge_b"],
            entry["judge_labels"]["judge_c"],
        ]
    return out


def run_agreement(labels_path: Path = LABELS) -> dict[str, Any]:
    data = load_labels(labels_path)
    report = agreement_report(build_rating_matrix(data), categories=3, threshold=0.6)
    report.update({
        "dataset_version": data.get("dataset_version", "1.0"),
        "source_labels": str(labels_path),
        "real_judge_run": bool(data.get("real_judge_run", False)),
        "honest_note": data.get(
            "honest_note",
            "judge 标签为离线确定性模拟，仅验证 kappa 管线；真实一致率待 judge key 复测",
        ),
    })
    return report


def main() -> int:
    report = run_agreement()
    output = ROOT / "reports" / "judge_agreement.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"kappa={report['kappa']} ({report['n_samples']} samples × {report['n_raters']} raters) -> {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
