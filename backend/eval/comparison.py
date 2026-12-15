"""D6: 三档 recall@5 评估扩展（纯向量 / 混合 / 混合+重排）+ 拒答率统计。

不改动 D4 的 `evaluate()`/`build_report()` 行为，避免覆盖基线报告。
"""

from __future__ import annotations

from typing import Any, Dict, List

from rag.hybrid_retriever import HybridRetriever
from rag.reranker import DEFAULT_REFUSE_THRESHOLD, rerank, should_refuse
from rag.retriever import Retriever

TIERS = ("pure_vector", "hybrid", "hybrid_rerank")


def evaluate_tier(
    retriever: Retriever,
    pairs: List[Dict[str, Any]],
    *,
    tier: str,
    top_k: int = 5,
    refuse_threshold: float = DEFAULT_REFUSE_THRESHOLD,
) -> Dict[str, Any]:
    """按指定档位评估；返回 recall、逐条明细、拒答率。"""
    if tier not in TIERS:
        raise ValueError(f"unknown tier: {tier}")
    hybrid = HybridRetriever(retriever) if tier != "pure_vector" else None
    details: List[Dict[str, Any]] = []
    hits = 0
    refusals = 0
    for pair in pairs:
        query = pair["query"]
        if hybrid is None:
            results = retriever.search(query, top_k=top_k)
        else:
            results = hybrid.search(query, top_k=20)
            if tier == "hybrid_rerank":
                results = rerank(query, results, top_k=top_k)
            else:
                results = results[:top_k]
        relevant = set(pair["relevant_doc_ids"])
        returned_ids = [r["doc_id"] for r in results]
        hit = bool(relevant & set(returned_ids))
        hits += int(hit)
        refused = should_refuse(
            results, refuse_threshold,
            reranked=(tier == "hybrid_rerank"),
        )
        refusals += int(refused)
        details.append({
            "id": pair.get("id", ""),
            "query": query,
            "relevant_doc_ids": sorted(relevant),
            "returned_doc_ids": returned_ids,
            "hit": hit,
            "refused": refused,
            "top_score": round(
                float(results[0].get("rerank_score" if tier == "hybrid_rerank" else "score", 0.0)), 4
            ) if results else None,
        })
    total = len(pairs)
    return {
        "tier": tier,
        "recall_at_5": round(hits / total, 4) if total else 0.0,
        "hits": hits,
        "total": total,
        "top_k": top_k,
        "refusal_rate": round(refusals / total, 4) if total else 0.0,
        "refusals": refusals,
        "refuse_threshold": refuse_threshold,
        "details": details,
        "missed_query_ids": [d["id"] for d in details if not d["hit"]],
    }


def build_comparison_report(
    results: Dict[str, Dict[str, Any]],
    *,
    pairs_path: str,
    baseline: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """组装三档对比报告；保留 D4 基线摘要用于检测是否被覆盖。"""
    tiers = {tier: {
        "recall_at_5": r["recall_at_5"],
        "refusal_rate": r["refusal_rate"],
        "hits": r["hits"],
        "total": r["total"],
        "missed_query_ids": r["missed_query_ids"],
    } for tier, r in results.items()}
    baseline_summary = None
    if baseline:
        baseline_summary = {
            "recall_at_5": baseline.get("recall_at_5"),
            "hits": baseline.get("hits"),
            "total_queries": baseline.get("total_queries"),
            "tier": baseline.get("tier"),
        }
    best = max(tiers, key=lambda t: tiers[t]["recall_at_5"])
    return {
        "metric": "recall@5",
        "pairs_file": str(pairs_path),
        "tiers": tiers,
        "best_tier": best,
        "pure_vector_baseline": baseline_summary,
        "honest_note": (
            "mock embedding + 提问口吻 query 的离线基线；数字验证管线与相对差异，"
            "不代表生产检索质量。拒答率按最高分低于阈值统计。"
        ),
        "details": {tier: r["details"] for tier, r in results.items()},
    }
