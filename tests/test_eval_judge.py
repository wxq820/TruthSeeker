"""B3：judge 解析/兜底与 run_eval 全链路 mock 测试。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from backend.eval.judge import (  # noqa: E402
    DIMENSIONS,
    MockJudge,
    OpenAIJudge,
    error_to_result,
    parse_score_response,
)
from backend.eval.prompts import build_judge_messages  # noqa: E402
from scripts.run_eval import aggregate, main, run_eval  # noqa: E402


def _sample(sid="s1"):
    class S:
        id = sid
        topic = "HTTP 缓存"
        claim = "RFC 9111 规定所有 GET 必须 no-store"
        difficulty = "easy"
        hallucination_type = "fabricated_citation"

    return S()


def _valid(score=4):
    return json.dumps({d: {"score": score, "reason": "ok"} for d in DIMENSIONS}, ensure_ascii=False)


class _FakeMessage:
    def __init__(self, content):
        self.content = content


class _FakeChoice:
    def __init__(self, content):
        self.message = _FakeMessage(content)


class _FakeResponse:
    def __init__(self, content):
        self.choices = [_FakeChoice(content)]


class _FakeCompletions:
    def __init__(self, content):
        self.content = content
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return _FakeResponse(self.content)


class _FakeClient:
    def __init__(self, content):
        self.chat = type("Chat", (), {"completions": _FakeCompletions(content)})()


def test_parse_valid_and_fenced_json():
    parsed = parse_score_response(_valid(5))
    assert set(parsed) == set(DIMENSIONS)
    assert all(v["score"] == 5 for v in parsed.values())
    fenced = "```json\n" + _valid(3) + "\n```"
    assert all(v["score"] == 3 for v in parse_score_response(fenced).values())


@pytest.mark.parametrize("bad", [
    "not json at all",
    json.dumps({"factuality": {"score": 4, "reason": "x"}}),  # 缺维度
    json.dumps({d: {"score": 9, "reason": "x"} for d in DIMENSIONS}),  # 越界
    json.dumps({d: {"score": 3.5, "reason": "x"} for d in DIMENSIONS}),  # 非整数
])
def test_parse_errors_are_rejected(bad):
    with pytest.raises(ValueError):
        parse_score_response(bad)


def test_mock_judge_failure_is_non_fatal():
    judge = MockJudge(responses=["bad output"])
    raw = judge.score({"id": "x", "topic": "t", "claim": "c"})
    converted = error_to_result(raw)
    assert converted["parse_error"]
    assert all(v["score"] == 0 for v in converted["dimensions"].values())


def test_openai_judge_uses_env_and_does_not_store_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-secret")
    seen = {}

    def factory():
        seen["factory_called"] = True
        return _FakeClient(_valid(4))

    judge = OpenAIJudge(client_factory=factory)
    result = judge.score({"id": "s1", "topic": "t", "claim": "c"})
    assert seen["factory_called"] is True
    assert all(v["score"] == 4 for v in result.values())
    assert "sk-test-secret" not in json.dumps(result)


def test_prompt_does_not_leak_expected_points():
    messages = build_judge_messages({"topic": "t", "claim": "c"})
    assert "challenge" not in json.dumps(messages).lower()
    assert "c" in messages[-1]["content"]


def test_run_eval_three_runs_and_mock_cli(tmp_path, capsys):
    out = tmp_path / "dry.json"
    rc = main([
        "--dataset", "data/eval/hallucination_v1.json",
        "--output", str(out),
        "--dry-run",
        "--runs", "3",
    ])
    assert rc == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["dataset_version"] == "1.0"
    assert report["judge_family"] == "mock"
    assert report["temperature"] == 0.7
    assert report["runs"] == 3
    assert report["sample_count"] == 36
    assert report["parse_error_count"] == 0
    assert report["dimensions"]["factuality"]["n_total"] == 36 * 3
    assert report["dimensions"]["factuality"]["std"] >= 0
    assert "expected_challenge_points" not in json.dumps(report["results"][0])
    assert "完成:" in capsys.readouterr().out


def test_aggregate_ignores_failed_runs():
    good = {d: {"score": 4, "reason": "ok"} for d in DIMENSIONS}
    bad = {d: {"score": 0, "reason": "parse_error"} for d in DIMENSIONS}
    stats = aggregate([[good, bad], [good, good]])
    assert stats["factuality"]["mean"] == 4.0
    assert stats["factuality"]["n_valid"] == 3
    assert stats["factuality"]["n_total"] == 4


def test_run_eval_mixed_failure_does_not_raise():
    judge = MockJudge(responses=[_valid(5), "not json", _valid(3)])
    report = run_eval(judge, [_sample()], "1.0", runs=3)
    assert report["parse_error_count"] == 1
    assert report["dimensions"]["factuality"]["n_valid"] == 2
    assert report["results"][0]["parse_errors"]
