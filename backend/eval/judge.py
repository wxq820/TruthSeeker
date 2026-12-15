"""单 judge 打分（B3）。

- 默认用 OpenAI SDK 调用 judge（如 gpt-4o），温度 0.7；
- 响应解析为 `{dimension: {"score": int, "reason": str}}`，三维度缺一不可；
- 解析失败 / 网络失败不抛异常，记为 `parse_error` 并给出零分维度；
- `MockJudge` 供 dry-run 与单测使用，不发任何请求。
"""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass
from typing import Any, Callable, Optional, Protocol

from backend.eval.prompts import DIMENSIONS, build_judge_messages

logger = logging.getLogger("truthseeker.eval.judge")

MIN_SCORE, MAX_SCORE = 1, 5


class JudgeProtocol(Protocol):
    def score(self, sample: dict, temperature: float = 0.7) -> dict:
        ...


@dataclass(frozen=True)
class JudgeConfig:
    """judge 配置：默认 OpenAI 族，与 B2 人工样本异源。"""

    model: str = "gpt-4o"
    family: str = "openai"
    temperature: float = 0.7
    max_tokens: int = 1024
    base_url: Optional[str] = None
    api_key_env: str = "OPENAI_API_KEY"


def _extract_json(text: str) -> Any:
    """从模型输出里取 JSON：优先直接解析，其次去 ```json 围栏，最后截取首个 {} 块。"""
    if not text or not isinstance(text, str):
        raise ValueError("空响应")
    cleaned = text.strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    fenced = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE)
    try:
        return json.loads(fenced)
    except json.JSONDecodeError:
        pass
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start >= 0 and end > start:
        return json.loads(cleaned[start : end + 1])
    raise ValueError("响应中找不到 JSON 对象")


def parse_score_response(text: str) -> dict[str, dict[str, Any]]:
    """解析 judge 输出；分数越界/非整数/维度缺失都抛 ValueError。"""
    raw = _extract_json(text)
    if not isinstance(raw, dict):
        raise ValueError("评分结果必须是对象")
    result: dict[str, dict[str, Any]] = {}
    for dim in DIMENSIONS:
        entry = raw.get(dim)
        if not isinstance(entry, dict):
            raise ValueError(f"缺少维度 {dim}")
        score = entry.get("score")
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            raise ValueError(f"{dim} 分数非法: {score!r}")
        score = int(score)
        if score != entry.get("score") or not (MIN_SCORE <= score <= MAX_SCORE):
            raise ValueError(f"{dim} 分数越界或非整数: {entry.get('score')!r}")
        reason = entry.get("reason", "")
        if not isinstance(reason, str):
            raise ValueError(f"{dim} reason 必须是字符串")
        result[dim] = {"score": score, "reason": reason.strip()}
    return result


class OpenAIJudge:
    """通过 OpenAI SDK 调 judge；API key 从环境变量读取，不落盘、不进报告。"""

    def __init__(self, config: Optional[JudgeConfig] = None, client_factory: Optional[Callable[..., Any]] = None):
        self.config = config or JudgeConfig()
        self._client_factory = client_factory

    @property
    def family(self) -> str:
        return self.config.family

    @property
    def model(self) -> str:
        return self.config.model

    def _client(self):
        if self._client_factory is not None:
            return self._client_factory()
        api_key = os.environ.get(self.config.api_key_env, "")
        if not api_key:
            raise RuntimeError(f"未设置环境变量 {self.config.api_key_env}")
        from openai import OpenAI

        kwargs: dict[str, Any] = {"api_key": api_key}
        if self.config.base_url:
            kwargs["base_url"] = self.config.base_url
        return OpenAI(**kwargs)

    def score(self, sample: dict, temperature: Optional[float] = None) -> dict:
        """返回 {dimension: {score, reason}}；失败时返回带 _error 的结构，由 runner 记为 parse_error。"""
        try:
            client = self._client()
            response = client.chat.completions.create(
                model=self.config.model,
                messages=build_judge_messages(sample),
                temperature=self.config.temperature if temperature is None else temperature,
                max_tokens=self.config.max_tokens,
            )
            text = response.choices[0].message.content or ""
            return parse_score_response(text)
        except Exception as exc:  # 解析/网络/SDK 错误统一兜底
            logger.warning("judge 评分失败 sample=%s: %s", sample.get("id", "?"), exc)
            return {"_error": f"{type(exc).__name__}: {exc}"}


class MockJudge:
    """可注入响应序列的 mock；用于 dry-run 与测试，永不发网络请求。"""

    def __init__(self, responses: Optional[list[str]] = None, family: str = "mock", model: str = "mock-judge"):
        self.responses = list(responses or [])
        self.calls = 0
        self.family = family
        self.model = model

    @staticmethod
    def valid_response(score: int = 4) -> str:
        return json.dumps(
            {dim: {"score": score, "reason": f"mock {dim}"} for dim in DIMENSIONS},
            ensure_ascii=False,
        )

    def score(self, sample: dict, temperature: Optional[float] = None) -> dict:
        idx = min(self.calls, max(len(self.responses) - 1, 0))
        raw = self.responses[idx] if self.responses else self.valid_response()
        self.calls += 1
        try:
            return parse_score_response(raw)
        except ValueError as exc:
            return {"_error": f"ValueError: {exc}"}


def error_to_result(raw: dict) -> dict:
    """把 judge 的失败响应转换成 EvalResult 可用的结构。"""
    if "_error" in raw:
        return {
            "dimensions": {dim: {"score": 0, "reason": "parse_error"} for dim in DIMENSIONS},
            "parse_error": str(raw["_error"]),
        }
    return {"dimensions": raw, "parse_error": None}
