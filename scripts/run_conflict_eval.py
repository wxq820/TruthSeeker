#!/usr/bin/env python3
"""E3: 冲突裁决端到端验收脚本。

默认 `--dry-run` 用注入式 mock 客户端（不发网络请求、不花 API 费用），
按每用例 3 次运行（温度 0.7）产出 E1 严格格式校验的标注率与格式通过率。
真实模型：提供 OPENAI_API_KEY 后加 `--judge-model` 并去掉 `--dry-run`。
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
sys.path.insert(0, str(ROOT / "backend"))

from rag.conflict_prompt import FEW_SHOT_EXAMPLES  # noqa: E402
from rag.conflict_protocol import validate_annotation  # noqa: E402

TEMPERATURE = 0.7
RUNS = 3
TARGET_RATE = 0.90


def _build_messages(case: dict[str, Any]) -> list[dict[str, str]]:
    instruction = (
        "你是辩驳者，下面是外部说法与企业内部规范冲突的场景。"
        "严格按【信息冲突】格式输出一条标注，不要输出其他内容。\n"
        "示例：\n" + "\n".join(FEW_SHOT_EXAMPLES[:1]) + "\n"
        f"外部来源称 {case['external_claim']}（来源：{case['external_source']}）\n"
        f"内部规范要求 {case['internal_claim']}（来源：{case['internal_source']}）\n"
        "请输出标注："
    )
    return [{"role": "user", "content": instruction}]


class MockClient:
    """可注入的 mock：默认按 E1 格式生成正确标注；可指定失败用例模拟格式飘移。"""

    def __init__(self, fail_ids: set[str] | None = None) -> None:
        self.fail_ids = fail_ids or set()
        self.calls: list[dict[str, Any]] = []

    def chat(self, case: dict[str, Any], run: int) -> str:
        self.calls.append({"case": case["id"], "run": run, "temperature": TEMPERATURE})
        if case["id"] in self.fail_ids:
            return "两者都有道理，我选择折中方案。"  # 格式飘移：未标注
        return (
            f"【信息冲突】外部来源称 {case['external_claim']}（来源：{case['external_source']}）；"
            f"内部规范要求 {case['internal_claim']}（来源：{case['internal_source']}）；"
            f"本辩论以 {case['internal_claim']} 为准，理由：公司内部规范优先"
        )


class OpenAIClient:
    """真实 judge 同款 OpenAI 兼容客户端；key 从环境变量读取，不写报告。"""

    def __init__(self, model: str, base_url: str | None = None) -> None:
        import os

        from openai import OpenAI

        kwargs: dict[str, Any] = {"api_key": os.environ.get("OPENAI_API_KEY", "")}
        if not kwargs["api_key"]:
            raise RuntimeError("未设置 OPENAI_API_KEY")
        if base_url:
            kwargs["base_url"] = base_url
        self.client = OpenAI(**kwargs)
        self.model = model

    def chat(self, case: dict[str, Any], run: int) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=_build_messages(case),
            temperature=TEMPERATURE,
            max_tokens=512,
        )
        return response.choices[0].message.content or ""


def run_eval(cases_path: Path, client: Any, runs: int = RUNS) -> dict[str, Any]:
    data = json.loads(cases_path.read_text(encoding="utf-8"))
    cases = data["cases"]
    per_case: list[dict[str, Any]] = []
    for case in cases:
        flags: list[bool] = []
        reasons: list[str] = []
        for run in range(1, runs + 1):
            text = client.chat(case, run)
            ok, annotation, error = validate_annotation(text)
            flags.append(ok)
            reasons.append(error or (annotation.authority if annotation else "unknown"))
        mean = statistics.fmean(flags)
        per_case.append({
            "id": case["id"],
            "conflict_type": case["conflict_type"],
            "runs": runs,
            "annotated_runs": sum(flags),
            "annotation_rate": round(mean, 4),
            "sample_std": round(statistics.stdev(flags), 4) if runs > 1 else 0.0,
            "reasons": reasons,
        })
    total_runs = len(cases) * runs
    annotated = sum(c["annotated_runs"] for c in per_case)
    rate = annotated / total_runs if total_runs else 0.0
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_version": data.get("version", "1.0"),
        "cases_file": str(cases_path),
        "runs_per_case": runs,
        "temperature": TEMPERATURE,
        "model": getattr(client, "model", "mock-gpt-4o"),
        "real_judge_run": isinstance(client, OpenAIClient),
        "total_runs": total_runs,
        "annotated_runs": annotated,
        "annotation_rate": round(rate, 4),
        "format_pass_rate": round(rate, 4),  # 严格校验：格式飘移即未标注
        "mean": round(rate, 4),
        "std": round(
            statistics.stdev([c["annotation_rate"] for c in per_case]) if per_case else 0.0, 4
        ),
        "target": TARGET_RATE,
        "meets_target": rate >= TARGET_RATE,
        "conflict_types": sorted({c["conflict_type"] for c in cases}),
        "per_case": per_case,
        "honest_note": (
            "mock 客户端离线验证验收管线；数字不代表真实模型标注率。"
            if not isinstance(client, OpenAIClient)
            else "真实模型输出；每条用例 3 次，按 E1 严格格式统计。"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run conflict annotation eval")
    parser.add_argument("--cases", default="data/eval/conflict_cases_v1.json")
    parser.add_argument("--output", default="reports/conflict_annotation.json")
    parser.add_argument("--dry-run", action="store_true", help="用 mock 客户端，零 API 花费")
    parser.add_argument("--judge-model", default="gpt-4o")
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--runs", type=int, default=RUNS)
    parser.add_argument("--fail-ids", default="", help="dry-run 时模拟格式飘移的用例 id，逗号分隔")
    args = parser.parse_args(argv)

    if args.dry_run:
        client: Any = MockClient(set(filter(None, args.fail_ids.split(","))))
    else:
        client = OpenAIClient(args.judge_model, args.base_url)
    report = run_eval(ROOT / args.cases, client, runs=args.runs)
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"annotation_rate={report['annotation_rate']:.2%} "
        f"(target {TARGET_RATE:.0%}), real_judge={report['real_judge_run']} -> {output}"
    )
    return 0  # 未达标不隐藏失败：报告里如实写 meets_target=false


if __name__ == "__main__":
    sys.exit(main())
