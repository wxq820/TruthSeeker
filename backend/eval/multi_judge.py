"""F1: 多 judge 投票与汇总。

三个异源 judge 并行给同一批样本打分；单 judge 失败不影响整体
（该 judge 该维度记为缺失）；汇总策略：每样本每维度取可用分数的中位数，
再对样本取均值/样本标准差。报告保留每个 judge 的逐维原始分。
"""

from __future__ import annotations

import asyncio
import statistics
from dataclasses import dataclass
from typing import Any, Protocol


class JudgeLike(Protocol):
    """与 B3 JudgeProtocol 对齐的最小接口。"""

    model: str
    family: str

    def score(self, sample: dict[str, Any], temperature: float | None = None) -> dict[str, Any]: ...


@dataclass(frozen=True)
class JudgeSpec:
    """一个 judge 的配置；family 用于异源防污染校验。"""

    name: str
    model: str
    family: str
    judge: JudgeLike


def _valid_score(raw: dict[str, Any], dim: str) -> int | None:
    entry = raw.get(dim)
    if not isinstance(entry, dict):
        return None
    score = entry.get("score")
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        return None
    if int(score) != score or not 1 <= int(score) <= 5:
        return None
    return int(score)


async def _score_one(
    spec: JudgeSpec,
    sample: dict[str, Any],
    temperature: float,
    semaphore: asyncio.Semaphore,
) -> tuple[str, dict[str, int | None]]:
    async with semaphore:
        # judge.score 是同步阻塞调用，放到线程里避免串行阻塞事件循环
        raw = await asyncio.to_thread(spec.judge.score, sample, temperature)
    scores: dict[str, int | None] = {}
    for dim in ("factuality", "rebuttal_hit", "constructiveness"):
        scores[dim] = None if "_error" in raw else _valid_score(raw, dim)
    return spec.name, scores


async def collect_votes(
    judges: list[JudgeSpec],
    samples: list[dict[str, Any]],
    *,
    temperature: float = 0.7,
    max_concurrency: int = 3,
) -> dict[str, Any]:
    """并行收集全部 judge × 样本的原始投票，失败记为 None。"""
    if not judges:
        raise ValueError("至少需要 1 个 judge")
    families = {j.family for j in judges}
    semaphore = asyncio.Semaphore(max(1, max_concurrency))
    tasks = [
        _score_one(spec, sample, temperature, semaphore)
        for sample in samples
        for spec in judges
    ]
    gathered = await asyncio.gather(*tasks, return_exceptions=True)

    votes: dict[str, dict[str, dict[str, int | None]]] = {
        sample["id"]: {j.name: {"factuality": None, "rebuttal_hit": None, "constructiveness": None} for j in judges}
        for sample in samples
    }
    errors: list[str] = []
    idx = 0
    for sample in samples:
        for spec in judges:
            result = gathered[idx]
            idx += 1
            if isinstance(result, BaseException):
                errors.append(f"{spec.name}/{sample['id']}: {type(result).__name__}: {result}")
                continue
            name, scores = result
            votes[sample["id"]][name] = scores
    return {
        "judges": [{"name": j.name, "model": j.model, "family": j.family} for j in judges],
        "judge_families": sorted(families),
        "distinct_families": len(families),
        "temperature": temperature,
        "votes": votes,
        "errors": errors,
    }


def aggregate_votes(votes_result: dict[str, Any]) -> dict[str, Any]:
    """每样本每维度取可用分数的中位数；汇总为均值/样本标准差。"""
    dims = ("factuality", "rebuttal_hit", "constructiveness")
    votes: dict[str, dict[str, dict[str, int | None]]] = votes_result["votes"]
    per_sample: dict[str, dict[str, Any]] = {}
    for sample_id, by_judge in votes.items():
        entry: dict[str, Any] = {"per_judge": by_judge, "median": {}, "n_valid": {}}
        for dim in dims:
            values = [scores[dim] for scores in by_judge.values() if scores.get(dim) is not None]
            entry["median"][dim] = round(statistics.median(values), 3) if values else None
            entry["n_valid"][dim] = len(values)
        per_sample[sample_id] = entry

    summary: dict[str, dict[str, Any]] = {}
    for dim in dims:
        values = [e["median"][dim] for e in per_sample.values() if e["median"][dim] is not None]
        summary[dim] = {
            "mean": round(statistics.fmean(values), 3) if values else 0.0,
            "std": round(statistics.stdev(values), 3) if len(values) > 1 else 0.0,
            "n_valid": len(values),
        }
    return {
        "judges": votes_result["judges"],
        "judge_families": votes_result["judge_families"],
        "distinct_families": votes_result["distinct_families"],
        "temperature": votes_result["temperature"],
        "aggregation": "per-sample per-dimension median of available judge scores; then mean/std across samples",
        "dimensions": summary,
        "per_sample": per_sample,
        "errors": votes_result["errors"],
        "valid": votes_result["distinct_families"] >= 2 and not votes_result["errors"],
    }
