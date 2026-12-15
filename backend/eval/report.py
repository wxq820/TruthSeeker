"""基线报告生成（B4）。

输入：B3 `run_eval.py` 写出的原始 JSON（reports/baseline_raw.json）。
输出：`reports/baseline.json`（机器读）+ `reports/baseline.md`（人读）。

关键设计：
- 原始维度名 factuality / rebuttal_hit 与计划里的 fact_accuracy / refute_hit_rate 做兼容映射；
- 同时记录「能力基线（纯 prompt，无工具无知识库）」与「系统基线（当前无工具版本）」的概念区分；
- 真实 judge 未运行时可用 --dry-run 数据生成预览报告，并明确标注 not_real_judge。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

# 报告对外维度名 -> B3 原始输出维度名（兼容两者的混合输入）
DIMENSION_ALIASES: dict[str, tuple[str, ...]] = {
    "fact_accuracy": ("fact_accuracy", "factuality"),
    "refute_hit_rate": ("refute_hit_rate", "rebuttal_hit"),
    "constructiveness": ("constructiveness",),
}

CAPABILITY_BASELINE_NOTE = "纯 prompt 调优能力基线（无工具、无知识库）"
SYSTEM_BASELINE_NOTE = "系统基线：当前无工具版本；与能力基线数值同源，概念上区分：后续对比的是能力基线→装上工具/知识库后的提升"


def _number(value: Any) -> float:
    try:
        return round(float(value), 3)
    except (TypeError, ValueError):
        return 0.0


def build_baseline(raw: dict[str, Any], dry_run: bool = False) -> dict[str, Any]:
    """从 B3 原始报告构造可引用的基线报告。"""
    raw_dims = raw.get("dimensions", {}) if isinstance(raw.get("dimensions"), dict) else {}
    dimensions: dict[str, dict[str, float]] = {}
    for public_name, aliases in DIMENSION_ALIASES.items():
        src = next((raw_dims[a] for a in aliases if a in raw_dims), {})
        dimensions[public_name] = {
            "mean": _number(src.get("mean", 0)),
            "std": _number(src.get("std", 0)),
        }

    judge_family = str(raw.get("judge_family", "unknown"))
    is_real = judge_family not in ("mock", "unknown", "")
    report: dict[str, Any] = {
        "dataset_version": raw.get("dataset_version", ""),
        "judge_model": raw.get("judge_model", "unknown"),
        "judge_family": judge_family,
        "temperature": _number(raw.get("temperature", 0.7)),
        "runs": int(raw.get("runs", 3)),
        "sample_count": int(raw.get("sample_count", 0)),
        "parse_error_count": int(raw.get("parse_error_count", 0)),
        "dimensions": dimensions,
        "baseline_note": CAPABILITY_BASELINE_NOTE,
        "system_baseline": {
            "note": SYSTEM_BASELINE_NOTE,
            "same_measurement_as_capability_baseline": True,
        },
        "source_report": str(raw.get("_source_report", "")),
        "real_judge_run": is_real and not dry_run,
    }
    if not report["real_judge_run"]:
        report["warning"] = "该报告来自 dry-run / mock judge，数字不可作为真实基线引用；需补齐真实 judge 后重新生成。"
    return report


def render_markdown(report: dict[str, Any]) -> str:
    """人读版：均分表格 + 与阶段对比的口径说明。"""
    lines = [
        "# TruthSeeker 基线报告",
        "",
        f"- 数据集版本：`{report['dataset_version']}`",
        f"- judge：`{report['judge_model']}`（族：`{report['judge_family']}`）",
        f"- 温度：{report['temperature']}，每样本运行次数：{report['runs']}，样本数：{report['sample_count']}",
        "",
        "## 各维度均分",
        "",
        "| 维度 | 均值 (1-5) | 标准差 |",
        "|---|---:|---:|",
    ]
    labels = {
        "fact_accuracy": "事实准确性",
        "refute_hit_rate": "反驳命中率",
        "constructiveness": "建设性",
    }
    for dim, stat in report["dimensions"].items():
        lines.append(f"| {labels.get(dim, dim)} (`{dim}`) | {stat['mean']} | {stat['std']} |")
    lines += [
        "",
        "## 基线口径（避免从 0% 算起的误导）",
        "",
        f"- **能力基线**：{CAPABILITY_BASELINE_NOTE}。这就是上表的数字。",
        f"- **系统基线**：{SYSTEM_BASELINE_NOTE}",
        "- 后续阶段的提升对比口径是「能力基线 → 装上工具/知识库」，不是「0% → Y%」。",
        "",
    ]
    if report.get("warning"):
        lines += [f"> ⚠️ {report['warning']}", ""]
    return "\n".join(lines)


def generate(raw_path: Path, json_out: Path, md_out: Path, dry_run: bool = False) -> dict[str, Any]:
    """读原始 JSON、写两份报告；返回生成的机器报告。"""
    raw = json.loads(raw_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("原始报告顶层必须是对象")
    raw["_source_report"] = str(raw_path)
    report = build_baseline(raw, dry_run=dry_run)
    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_out.write_text(render_markdown(report), encoding="utf-8")
    return report


def _main() -> int:
    parser = argparse.ArgumentParser(description="从 run_eval 原始 JSON 生成基线报告")
    parser.add_argument("--raw", default="reports/baseline_raw.json")
    parser.add_argument("--output", default="reports/baseline.json")
    parser.add_argument("--md", default="reports/baseline.md")
    parser.add_argument("--dry-run", action="store_true", help="原始报告来自 mock judge，标记为不可引用")
    args = parser.parse_args()
    resolve = lambda p: p if Path(p).is_absolute() else ROOT / p  # noqa: E731
    report = generate(resolve(args.raw), resolve(args.output), resolve(args.md), dry_run=args.dry_run)
    print(
        f"基线报告生成: {args.output} / {args.md}; "
        f"judge={report['judge_model']}, real={report['real_judge_run']}, "
        f"dims={ {k: v['mean'] for k, v in report['dimensions'].items()} }"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
