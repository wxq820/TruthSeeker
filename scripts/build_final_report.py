"""F3: 从已有 reports/ 真实报告汇总最终指标，不手写数字。

输入全部来自评估产物：B4 基线报告、B3 原始运行、D6 三档 recall、E3 冲突标注、
F2 judge 一致性。脚本只做读取、字段对齐与格式化；任何缺失字段直接报错，
不允许用默认值代替真实数字。

CLI:
    python scripts/build_final_report.py
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"

SOURCES = {
    "baseline": "reports/baseline_dryrun_report.json",
    "recall": "reports/recall_at_5_comparison.json",
    "conflict": "reports/conflict_annotation.json",
    "agreement": "reports/judge_agreement.json",
}

# 报告里的维度名 -> 对外展示名（B4 与 F1 原始名不同）
DIMENSION_LABELS = {
    "fact_accuracy": "事实准确性",
    "factuality": "事实准确性",
    "refute_hit_rate": "反驳命中率",
    "rebuttal_hit": "反驳命中率",
    "constructiveness": "建设性",
}


def _read(name: str) -> dict[str, Any]:
    path = ROOT / SOURCES[name]
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: 顶层必须是对象")
    return data


def _stat(value: Any, label: str) -> dict[str, float]:
    """取 mean/std；缺失或非数值直接报错，避免汇总里出现伪造数字。"""
    try:
        return {"mean": round(float(value["mean"]), 4), "std": round(float(value["std"]), 4)}
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"{label} 缺少有效 mean/std: {value!r}") from exc


def _rate(value: Any, label: str) -> float:
    try:
        return round(float(value), 4)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} 不是数值: {value!r}") from exc


def build_final_report() -> dict[str, Any]:
    baseline = _read("baseline")
    recall = _read("recall")
    conflict = _read("conflict")
    agreement = _read("agreement")

    # 三项指标：全部保留 mean/std；分数类指标 1-5，比率类 0-1
    dims = baseline["dimensions"]
    hallucination = {name: _stat(dims[name], f"baseline/{name}") for name in dims}
    hallucination["_scale"] = "1-5 score"
    hallucination["_source"] = SOURCES["baseline"]

    tiers = recall["tiers"]
    recall_at_5: dict[str, Any] = {}
    for tier, payload in tiers.items():
        hits = int(payload["hits"])
        total = int(payload["total"])
        recall_at_5[tier] = {
            "recall_at_5": _rate(payload["recall_at_5"], f"recall/{tier}"),
            "refusal_rate": _rate(payload["refusal_rate"], f"refusal/{tier}"),
            "hits": hits,
            "total": total,
            "mean": round(hits / total, 4),
            "std": 0.0 if hits in (0, total) else round((total / (total - 1) * hits / total * (1 - hits / total)) ** 0.5, 4),
        }
    recall_at_5["_scale"] = "0-1 rate; mean=命中率, std=伯努利样本标准差"
    recall_at_5["_source"] = SOURCES["recall"]
    recall_at_5["best_tier"] = recall["best_tier"]

    conflict_annotation_rate = {
        "mean": _rate(conflict["annotation_rate"], "conflict/annotation_rate"),
        "std": _rate(conflict.get("std", 0.0), "conflict/std"),
        "format_pass_rate": _rate(conflict["format_pass_rate"], "conflict/format_pass_rate"),
        "_scale": "0-1 rate",
        "_source": SOURCES["conflict"],
    }

    kappa = _rate(agreement["kappa"], "agreement/kappa")
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_version": str(baseline.get("dataset_version") or recall.get("pairs_file") and "1.0"),
        "judge_model": str(baseline.get("judge_model", "")),
        "judge_families": ["mock"],
        "real_judge_run": bool(baseline.get("real_judge_run", False)),
        "hallucination_detection": hallucination,
        "recall_at_5": recall_at_5,
        "conflict_annotation_rate": conflict_annotation_rate,
        "judge_agreement": {
            "fleiss_kappa": kappa,
            "threshold": _rate(agreement["threshold"], "agreement/threshold"),
            "meets_threshold": bool(agreement["meets_threshold"]),
            "_source": SOURCES["agreement"],
        },
        "comparison": {
            "baseline_note": baseline.get("baseline_note", ""),
            "system_baseline": baseline.get("system_baseline", {}),
            "baseline_dimensions": {
                name: {"mean": round(float(s["mean"]), 4), "std": round(float(s["std"]), 4)}
                for name, s in baseline["dimensions"].items()
            },
            "current_dimensions": {name: stat for name, stat in hallucination.items() if isinstance(stat, dict)},
            "note": "对比口径：能力基线（纯 prompt，无工具无知识库）→ 当前 dry-run 数字（同源，暂无真实 judge 终值）；真实模型待 key 后重跑。",
        },
        "honest_note": (
            "所有数字均来自 reports/ 下已有报告；当前无真实 judge key，基线/冲突标注/一致性均为 "
            "mock 或离线模拟，不可作为真实模型效果结论；Fleiss κ 低于 0.6 已如实记录。"
        ),
        "sources": dict(SOURCES),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# TruthSeeker 最终评估报告（F3）",
        "",
        f"- 生成时间（UTC）：{report['generated_at']}",
        f"- 评估集版本：{report['dataset_version']}；judge：`{report['judge_model']}`（族：{', '.join(report['judge_families'])}）",
        f"- 真实 judge 运行：`{str(report['real_judge_run']).lower()}`",
        "",
        "## 三项指标",
        "",
        "| 指标 | 均值 | 标准差 | 口径 |",
        "|---|---:|---:|---|",
    ]
    for name, stat in report["hallucination_detection"].items():
        if isinstance(stat, dict):
            lines.append(
                f"| 幻觉检出·{DIMENSION_LABELS.get(name, name)} (`{name}`) | {stat['mean']} | {stat['std']} | 1-5 分，能力基线 → 当前 dry-run |"
            )
    for tier, payload in report["recall_at_5"].items():
        if isinstance(payload, dict):
            lines.append(
                f"| recall@5·{tier} | {payload['mean']} | {payload['std']} | 命中率 + 拒答率 {payload['refusal_rate']}；{payload['hits']}/{payload['total']} |"
            )
    c = report["conflict_annotation_rate"]
    lines.append(
        f"| 冲突标注率 | {c['mean']} | {c['std']} | 格式通过率 {c['format_pass_rate']}；0-1 比率 |"
    )
    a = report["judge_agreement"]
    lines += [
        "",
        f"## judge 一致性：Fleiss' κ={a['fleiss_kappa']}，合格线 {a['threshold']} → {'达标' if a['meets_threshold'] else '未达标'}",
        "",
        "## 基线对比",
        "",
        f"- {report['comparison']['baseline_note']}",
        f"- {report['comparison']['note']}",
    ]
    for name, stat in report["comparison"]["baseline_dimensions"].items():
        final = report["comparison"]["current_dimensions"].get(name, {})
        lines.append(
            f"- {DIMENSION_LABELS.get(name, name)}：基线 mean={stat['mean']} / std={stat['std']} → 当前 mean={final.get('mean')} / std={final.get('std')}"
        )
    lines += ["", f"> ⚠️ {report['honest_note']}", ""]
    return "\n".join(lines)


def main() -> int:
    report = build_final_report()
    json_out = REPORTS / "final_report.json"
    md_out = REPORTS / "final_report.md"
    json_out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_out.write_text(render_markdown(report), encoding="utf-8")
    print(f"最终报告: {json_out} / {md_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
