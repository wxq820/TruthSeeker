#!/usr/bin/env python3
"""一条命令跑幻觉检出评估（B3）。

用法：
    python scripts/run_eval.py --dry-run
    python scripts/run_eval.py --dataset data/eval/hallucination_v1.json \
        --judge gpt-4o --output reports/baseline_raw.json

真实运行需要 OPENAI_API_KEY；key 不写进报告、不落盘。
每次跑 N 次（默认 3），温度 0.7，输出逐条结果、逐维度均值/标准差和汇总。
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.eval.dataset import DatasetError, load_dataset  # noqa: E402
from backend.eval.judge import (  # noqa: E402
    JudgeConfig,
    JudgeProtocol,
    MockJudge,
    OpenAIJudge,
    error_to_result,
)
from backend.eval.prompts import DIMENSIONS  # noqa: E402


def aggregate(runs_per_sample: list[list[dict]]) -> dict[str, Any]:
    """按维度算有效分数的均值与样本标准差；解析失败的运行不计入。"""
    dimensions: dict[str, Any] = {}
    for dim in DIMENSIONS:
        scores = [
            r[dim]["score"]
            for runs in runs_per_sample
            for r in runs
            if dim in r and isinstance(r[dim].get("score"), int) and r[dim]["score"] > 0
        ]
        if scores:
            mean = round(statistics.fmean(scores), 3)
            stdev = round(statistics.stdev(scores), 3) if len(scores) > 1 else 0.0
        else:
            mean, stdev = 0.0, 0.0
        dimensions[dim] = {
            "mean": mean,
            "std": stdev,
            "n_valid": len(scores),
            "n_total": sum(len(runs) for runs in runs_per_sample),
        }
    return dimensions


def run_eval(judge: JudgeProtocol, samples: list, version: str, runs: int = 3) -> dict[str, Any]:
    """对每条样本重复评分 runs 次；单条失败不影响整批。"""
    results = []
    all_runs: list[list[dict]] = []
    parse_errors = 0
    for sample in samples:
        sample_runs: list[dict] = []
        errors: list[str] = []
        for _ in range(runs):
            raw = judge.score({"id": sample.id, "topic": sample.topic, "claim": sample.claim})
            converted = error_to_result(raw)
            sample_runs.append(converted["dimensions"])
            if converted["parse_error"]:
                errors.append(converted["parse_error"])
                parse_errors += 1
        all_runs.append(sample_runs)
        results.append(
            {
                "sample_id": sample.id,
                "difficulty": sample.difficulty,
                "hallucination_type": sample.hallucination_type,
                "runs": sample_runs,
                "parse_errors": errors,
            }
        )
    summary = aggregate(all_runs)
    return {
        "dataset_version": version,
        "sample_count": len(samples),
        "judge_model": getattr(judge, "model", "unknown"),
        "judge_family": getattr(judge, "family", "unknown"),
        "temperature": 0.7,
        "runs": runs,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "parse_error_count": parse_errors,
        "dimensions": summary,
        "results": results,
        "note": "judge 只看到 claim/topic，不接收 expected_challenge_points（防泄题）",
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="幻觉检出评估（单 judge 打分）")
    parser.add_argument("--dataset", default="data/eval/hallucination_v1.json")
    parser.add_argument("--judge", default="gpt-4o", help="judge 模型名，如 gpt-4o")
    parser.add_argument("--judge-family", default="openai")
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--output", default="reports/baseline_raw.json")
    parser.add_argument("--dry-run", action="store_true", help="用 mock judge，不发请求、不花钱")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.runs < 1:
        print("--runs 必须 >= 1", file=sys.stderr)
        return 2
    dataset_path = Path(args.dataset)
    if not dataset_path.is_absolute():
        dataset_path = ROOT / dataset_path
    try:
        version, samples = load_dataset(dataset_path)
    except DatasetError as exc:
        print(f"数据集校验失败: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        judge: JudgeProtocol = MockJudge(model="mock-judge", family="mock")
    else:
        judge = OpenAIJudge(
            JudgeConfig(
                model=args.judge,
                family=args.judge_family,
                temperature=args.temperature,
            )
        )

    report = run_eval(judge, samples, version, runs=args.runs)
    out = Path(args.output)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"完成: {report['sample_count']} 样本 × {report['runs']} 次, "
        f"judge={report['judge_model']} ({report['judge_family']}), "
        f"parse_errors={report['parse_error_count']}, 报告={out}"
    )
    for dim, stat in report["dimensions"].items():
        print(f"  {dim}: mean={stat['mean']} std={stat['std']} (n={stat['n_valid']}/{stat['n_total']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
