"""
D4: 检索质量评估 —— recall@5，可复现报告。

口径：每个 query 的 top-5 结果中，命中 relevant_doc_ids 中任意一个即算 hit。
recall@5 = hits / total_queries。

设计约束：
- 检索本身确定性（bigram 哈希 + 余弦 + 稳定排序），无随机性；重跑结果一致。
- 报告记录 embedder/store 版本与维度、每个 query 的命中明细，可定位失败项。
- 诚实原则：低于 60% 如实写入报告并标注回退策略状态，不美化数字。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))

from rag.retriever import Retriever  # noqa: E402

RECALL_TARGET = 0.60
TIERS = ("pure_vector", "hybrid", "hybrid_rerank")


def load_pairs(path: str | Path) -> List[Dict[str, Any]]:
    """读取查询对，校验结构。"""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    pairs = data.get("pairs", []) if isinstance(data, dict) else data
    if not pairs:
        raise ValueError("no query pairs found")
    for p in pairs:
        if not p.get("query") or not p.get("relevant_doc_ids"):
            raise ValueError(f"invalid pair: {p.get('id', '?')}")
    return pairs


def evaluate(
    retriever: Retriever,
    pairs: List[Dict[str, Any]],
    top_k: int = 5,
) -> Dict[str, Any]:
    """计算 recall@5 与逐条命中明细。"""
    details: List[Dict[str, Any]] = []
    hits = 0
    for pair in pairs:
        results = retriever.search(pair["query"], top_k=top_k)
        returned_ids = [r["doc_id"] for r in results]
        relevant = set(pair["relevant_doc_ids"])
        hit = bool(relevant & set(returned_ids))
        if hit:
            hits += 1
        details.append({
            "id": pair.get("id", ""),
            "query": pair["query"],
            "relevant_doc_ids": sorted(relevant),
            "returned_doc_ids": returned_ids,
            "hit": hit,
            "top_score": round(results[0]["score"], 4) if results else None,
            "from_doc": pair.get("from_doc", ""),
        })
    recall = hits / len(pairs) if pairs else 0.0
    return {
        "recall_at_5": round(recall, 4),
        "hits": hits,
        "total": len(pairs),
        "top_k": top_k,
        "details": details,
        "missed": [d["id"] for d in details if not d["hit"]],
    }


def build_report(
    eval_result: Dict[str, Any],
    *,
    retriever: Retriever,
    pairs_path: str | Path,
    tier: str = "pure_vector",
) -> Dict[str, Any]:
    """组装报告：配置、数字、逐条明细、回退策略状态。"""
    recall = eval_result["recall_at_5"]
    below_target = recall < RECALL_TARGET
    return {
        "tier": tier,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "pairs_file": str(pairs_path),
        "metric": "recall@5",
        "definition": "top-5 results contain any relevant doc_id",
        "recall_at_5": recall,
        "hits": eval_result["hits"],
        "total_queries": eval_result["total"],
        "missed_query_ids": eval_result["missed"],
        "config": {
            "embedder": retriever.embedder.model_name,
            "embedder_dimension": retriever.embedder.dimension,
            "vector_store": type(retriever.store).__name__,
            "random_seed": None,
            "determinism_note": "bigram hashing + cosine + stable sort; no randomness; reruns identical",
        },
        "target": RECALL_TARGET,
        "below_target": below_target,
        "caveats": [
            "mock embedding 的 bigram 哈希向量不等同于 bge 语义向量；本数字验证管线正确性，不代表生产检索质量",
            "语料仅 10 篇文档，top-5 覆盖半数文档，口径宽松；扩大语料后数字可能显著下降",
            "query 答案为文档条款，但以提问口吻改写；仍非真实用户分布",
            "简历引用时必须写明「mock embedding 离线基线」；真实数字待 bge 模型 + 真实语料复测",
        ],
        "fallback_policy": {
            "step_1": "recall@5 < 60% → 换 bge-base-zh-v1.5 重测",
            "step_2": "仍 < 60% → 加段内标题感知切块",
            "step_3": "仍 < 60% → 接受 demo 水平，报告与简历明确标注「检索质量待真实数据验证」",
            "executed": "none",
            "honest_label": (
                "mock embedding 离线基线，数字仅验证评估管线正确性；"
                "检索质量待真实 embedding 模型验证"
                if retriever.embedder.model_name.startswith("mock")
                else "真实 embedding 检索结果"
            ),
        },
        "details": eval_result["details"],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate recall@5 for RAG retrieval")
    parser.add_argument("--pairs", default="data/eval/retrieval_pairs.json")
    parser.add_argument("--output", default="reports/recall_at_5_pure_vector.json")
    parser.add_argument("--docs", default="data/internal-docs")
    parser.add_argument("--persist", default="data/chroma-eval")
    parser.add_argument("--embedder", choices=["mock", "bge"], default="mock")
    parser.add_argument("--store", choices=["local", "chroma"], default="local")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument(
        "--compare", metavar="BASELINE_JSON",
        help="D6: 生成三档对比报告；指定 D4 基线文件用于核对（不会覆盖它）",
    )
    args = parser.parse_args(argv)

    if args.compare:
        from eval.comparison import build_comparison_report, evaluate_tier

        baseline_path = Path(args.compare)
        baseline = json.loads(baseline_path.read_text(encoding="utf-8")) if baseline_path.exists() else None
        pairs_path = Path(args.pairs)
        pairs = load_pairs(pairs_path)
        retriever = Retriever(
            persist_path=args.persist,
            embedder_kind=args.embedder,
            store_kind=args.store,
        )
        retriever.ingest_directory(Path(args.docs))
        tiers = {
            tier: evaluate_tier(retriever, pairs, tier=tier, top_k=args.top_k)
            for tier in TIERS
        }
        report = build_comparison_report(tiers, pairs_path=pairs_path, baseline=baseline)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        for tier, r in tiers.items():
            print(f"{tier}: recall@{args.top_k} = {r['recall_at_5']:.2%} "
                  f"({r['hits']}/{r['total']}), 拒答率 {r['refusal_rate']:.2%}")
        print(f"三档对比报告 -> {output}")
        return 0

    pairs_path = Path(args.pairs)
    pairs = load_pairs(pairs_path)
    retriever = Retriever(
        persist_path=args.persist,
        embedder_kind=args.embedder,
        store_kind=args.store,
    )
    retriever.ingest_directory(Path(args.docs))
    result = evaluate(retriever, pairs, top_k=args.top_k)
    report = build_report(result, retriever=retriever, pairs_path=pairs_path)

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"recall@{args.top_k} = {result['recall_at_5']:.2%} "
          f"({result['hits']}/{result['total']}) -> {output}")
    if report["below_target"]:
        print("NOTE: below 60% target; see fallback_policy in report.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
