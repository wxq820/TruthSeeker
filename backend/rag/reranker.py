"""D6: 重排与拒答 —— 启发式 reranker（零模型依赖）+ 证据阈值判定。

重排信号：文档名/标题命中、关键词命中、原始检索分数、长度惩罚。
拒答：最高分低于阈值或无检索结果时返回 should_refuse=True，
提示词与前端据此要求模型明确回答「知识库未收录，无法确认」。
"""

from __future__ import annotations

from typing import Any, Dict, List

from rag.hybrid_retriever import tokenize

DEFAULT_REFUSE_THRESHOLD = 0.15


def _overlap(query: str, text: str) -> float:
    q = set(tokenize(query))
    t = set(tokenize(text))
    if not q or not t:
        return 0.0
    return len(q & t) / len(q)


def rerank(
    query: str,
    results: List[Dict[str, Any]],
    *,
    top_k: int = 5,
    doc_name_bonus: float = 0.10,
    heading_bonus: float = 0.06,
    length_penalty: bool = True,
) -> List[Dict[str, Any]]:
    """启发式重排，不改原文，仅新增 rerank_score 并按其降序取 top_k。"""
    scored: List[Dict[str, Any]] = []
    for r in results:
        base = float(r.get("score", 0.0))
        # RRF 分数较小（~0.03），归一化到与 bonus 同量级
        base = min(base * 5.0, 1.0)
        bonus = 0.0
        if _overlap(query, r.get("doc_name", "")) > 0:
            bonus += doc_name_bonus
        overlap_heading = _overlap(query, r.get("heading_path", ""))
        if overlap_heading > 0:
            bonus += heading_bonus * (1 + overlap_heading)
        overlap_content = _overlap(query, " ".join(r.get("content", "").split("\n")[:3]))
        bonus += 0.15 * overlap_content
        length = len(r.get("content", ""))
        penalty = min(length / 4000.0, 0.05) if length_penalty else 0.0
        item = dict(r)
        item["rerank_score"] = round(base + bonus - penalty, 6)
        scored.append(item)
    scored.sort(key=lambda r: (-r["rerank_score"], r.get("doc_id", ""), r.get("start_char", 0)))
    return scored[:top_k]


def should_refuse(
    results: List[Dict[str, Any]],
    threshold: float = DEFAULT_REFUSE_THRESHOLD,
    *,
    reranked: bool = False,
) -> bool:
    """无结果，或最高分低于阈值 → 证据不足，应拒答。"""
    if not results:
        return True
    key = "rerank_score" if reranked else "score"
    best = max(float(r.get(key, 0.0)) for r in results)
    return best < threshold


def refusal_instruction() -> str:
    """注入提示词的拒答规则（D6）。"""
    return (
        "\n\n【证据不足处理规则】\n"
        "如果检索结果为空、相关度低或缺少直接依据，必须明确回答「知识库未收录，无法确认」，"
        "禁止编造规范条款、编号、数值或来源；不得用常识补全内部规范。\n"
        "只有依据检索结果中的原文段落才能给出肯定结论，并按引用规范附上 [REF ...] 标记。"
    )
