"""Token 估算、usage 解析与成本计算。

原则：
1. 优先用 API 返回的 usage（prompt_tokens / completion_tokens）；
2. 没有 usage 时用本地估算（中文按 1 字 ≈ 1 token，英文按 4 字符 ≈ 1 token）；
3. check_budget() 供 C4 的 token 预算终止条件复用，避免另算一套。
"""

import re
from dataclasses import dataclass
from typing import Optional

from core.pricing import Price, pricing_table

_CJK = re.compile(r"[\u4e00-\u9fff\u3040-\u30ff]")
_LATIN_WORD = re.compile(r"[A-Za-z0-9_]+|\S")


def estimate_tokens(text: str) -> int:
    """离线估算 token 数：CJK 每字 1 token，其余按 4 字符 ≈ 1 token。"""
    if not text:
        return 0
    cjk = len(_CJK.findall(text))
    non_cjk = len(text) - cjk
    return max(1, cjk + (non_cjk + 3) // 4)


def estimate_messages_tokens(messages: list) -> int:
    """估算整组对话的 prompt token（含少量消息格式开销）。"""
    return sum(estimate_tokens(str(m.get("content", ""))) + 4 for m in messages)


@dataclass(frozen=True)
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    source: str = "estimated"  # "api" = 真实 usage；"estimated" = 本地估算

    @property
    def is_real(self) -> bool:
        return self.source == "api"


def parse_usage(data: dict) -> Optional[Usage]:
    """从 OpenAI 兼容响应的 usage 字段解析；Anthropic 的 input_tokens/output_tokens 也兼容。"""
    usage = data.get("usage") if isinstance(data, dict) else None
    if not isinstance(usage, dict):
        return None
    prompt = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
    completion = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
    total = int(usage.get("total_tokens") or (prompt + completion))
    if prompt <= 0 and completion <= 0:
        return None
    return Usage(prompt, completion, total, source="api")


def resolve_usage(data: Optional[dict], messages: Optional[list] = None, content: str = "") -> Usage:
    """有真实 usage 用真实值；否则按消息与输出内容估算。"""
    real = parse_usage(data or {})
    if real:
        return real
    prompt = estimate_messages_tokens(messages or [])
    completion = estimate_tokens(content)
    prompt = estimate_messages_tokens(messages or [])
    completion = estimate_tokens(content)
    return Usage(prompt, completion, prompt + completion, source="estimated")


def calculate_cost(usage: Usage, model_name: str, price: Optional[Price] = None) -> float:
    """按价格表计算 USD 成本。"""
    p = price or pricing_table.get_price(model_name)
    return (
        usage.prompt_tokens * p.input_per_million + usage.completion_tokens * p.output_per_million
    ) / 1_000_000


def check_budget(used_tokens: int, limit: int) -> bool:
    """已用 token 是否仍在预算内（C4 终止条件直接调用）。limit <= 0 表示不限。"""
    if limit <= 0:
        return True
    return used_tokens < limit
