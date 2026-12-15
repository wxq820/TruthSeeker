"""F1: 异源多 judge 并行投票、中位数汇总与失败降级测试。"""

import asyncio

from eval.multi_judge import JudgeSpec, aggregate_votes, collect_votes

DIMS = ("factuality", "rebuttal_hit", "constructiveness")


class ScriptedJudge:
    def __init__(self, model: str, family: str, scores: dict[str, int], error: bool = False):
        self.model = model
        self.family = family
        self.scores = scores
        self.error = error
        self.calls = 0

    def score(self, sample: dict, temperature: float | None = None) -> dict:
        self.calls += 1
        if self.error:
            return {"_error": "mock judge failure"}
        return {dim: {"score": self.scores[dim], "reason": "mock"} for dim in DIMS}


def _specs():
    return [
        JudgeSpec("gpt", "gpt-4o", "openai", ScriptedJudge("gpt-4o", "openai", {d: 5 for d in DIMS})),
        JudgeSpec("claude", "claude-3", "anthropic", ScriptedJudge("claude-3", "anthropic", {d: 3 for d in DIMS})),
        JudgeSpec("gemini", "gemini", "google", ScriptedJudge("gemini", "google", {d: 4 for d in DIMS})),
    ]


def test_three_judges_parallel_and_median_aggregation():
    specs = _specs()
    samples = [{"id": "s1", "claim": "a"}, {"id": "s2", "claim": "b"}]
    votes = asyncio.run(collect_votes(specs, samples))
    assert votes["distinct_families"] == 3
    assert all(j.calls == 2 for j in (s.judge for s in specs))
    result = aggregate_votes(votes)
    assert result["valid"] is True
    for dim in DIMS:
        assert result["dimensions"][dim]["mean"] == 4.0
    assert result["per_sample"]["s1"]["median"]["factuality"] == 4


def test_single_judge_failure_does_not_break_others():
    specs = _specs()
    specs[2].judge.error = True
    samples = [{"id": "s1", "claim": "a"}]
    votes = asyncio.run(collect_votes(specs, samples))
    assert votes["votes"]["s1"]["gemini"]["factuality"] is None
    result = aggregate_votes(votes)
    # 两个有效分数 5/3 → 中位数 4；失败 judge 不污染结果
    for dim in DIMS:
        assert result["dimensions"][dim]["mean"] == 4.0
    assert result["per_sample"]["s1"]["n_valid"][dim] == 2
    assert result["valid"] is True  # 失败记为缺失，非整体错误


def test_raises_error_when_no_judges():
    try:
        asyncio.run(collect_votes([], [{"id": "s1"}]))
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_same_family_marked_invalid():
    j = ScriptedJudge("a", "openai", {d: 4 for d in DIMS})
    specs = [JudgeSpec("a", "a", "openai", j), JudgeSpec("b", "b", "openai", j)]
    votes = asyncio.run(collect_votes(specs, [{"id": "s1"}]))
    assert aggregate_votes(votes)["valid"] is False
