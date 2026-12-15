"""D6: 清洗 / 混合检索 / 重排拒答 / 三档评估 的本地回归测试。"""

import json
from pathlib import Path

import pytest

from eval.comparison import build_comparison_report, evaluate_tier
from rag.cleaning import clean_text
from rag.hybrid_retriever import BM25, HybridRetriever, rrf_fuse, tokenize
from rag.reranker import rerank, refusal_instruction, should_refuse
from rag.chunking import chunk_text
from rag.retriever import Retriever

ROOT = Path(__file__).resolve().parents[1]
PAIRS = ROOT / "data" / "eval" / "retrieval_pairs.json"


def test_clean_text_removes_fences_and_table_separators():
    raw = "# 标题\n\n```python\nprint('x')\n```\n\n| 字段 | 值 |\n| --- | --- |\n| A | 1 |\n\n\n正文"
    cleaned = clean_text(raw)
    assert "```" not in cleaned
    assert "| --- |" not in cleaned
    assert "print('x')" in cleaned
    assert "单元格1: A；单元格2: 1" in cleaned
    assert "\n\n\n" not in cleaned


def test_bm25_and_rrf_are_deterministic():
    docs = ["UUID 资源标识符规范", "日志保留 90 天", "量子力学实验"]
    bm25 = BM25(docs)
    scores = bm25.scores("UUID 标识符")
    assert scores[0] > scores[1]
    assert scores == bm25.scores("UUID 标识符")
    assert rrf_fuse([["a", "b"], ["b", "c"]])[:2] == ["b", "a"]
    assert tokenize("UUID 标识符")  # 中英混合分词非空


def _retriever(tmp_path):
    r = Retriever(persist_path=tmp_path / "chroma")
    r.ingest_chunks(chunk_text("# A\n\nUUID 资源标识符规范", doc_id="a", doc_name="A"))
    r.ingest_chunks(chunk_text("# B\n\n日志保留 90 天", doc_id="b", doc_name="B"))
    return r


def test_hybrid_search_filters_and_rerank_refusal(tmp_path):
    r = _retriever(tmp_path)
    hybrid = HybridRetriever(r)
    results = hybrid.search("UUID 资源标识符", top_k=2)
    assert results and results[0]["doc_id"] == "a"
    assert "search_text" in results[0] and "content" in results[0]
    filtered = hybrid.search("UUID 资源标识符", top_k=2, filters={"doc_id": ["b"]})
    assert all(x["doc_id"] == "b" for x in filtered)
    reranked = rerank("UUID 资源标识符", results)
    assert reranked and "rerank_score" in reranked[0]
    assert should_refuse([]) is True
    assert "知识库未收录" in refusal_instruction()


def test_evaluate_tier_and_comparison_report(tmp_path):
    r = _retriever(tmp_path)
    pairs = [
        {"id": "q1", "query": "UUID 资源标识符", "relevant_doc_ids": ["a"]},
        {"id": "q2", "query": "量子力学波函数坍塌", "relevant_doc_ids": ["missing"]},
    ]
    tiers = {t: evaluate_tier(r, pairs, tier=t) for t in ("pure_vector", "hybrid", "hybrid_rerank")}
    assert tiers["hybrid"]["hits"] >= 1
    report = build_comparison_report(
        tiers, pairs_path=PAIRS, baseline={"tier": "pure_vector", "recall_at_5": 0.5, "hits": 1, "total_queries": 2}
    )
    assert report["best_tier"] in tiers
    assert report["pure_vector_baseline"]["hits"] == 1
    assert "mock" in report["honest_note"]
    with pytest.raises(ValueError):
        evaluate_tier(r, pairs, tier="unknown")


def test_cli_compare_writes_report_without_touching_baseline(tmp_path):
    baseline = ROOT / "reports" / "recall_at_5_pure_vector.json"
    before = baseline.read_bytes() if baseline.exists() else None
    output = tmp_path / "comparison.json"
    from eval.retrieval_eval import main

    rc = main([
        "--pairs", str(PAIRS),
        "--output", str(output),
        "--persist", str(tmp_path / "chroma"),
        "--docs", str(ROOT / "data" / "internal-docs"),
        "--compare", str(baseline),
    ])
    assert rc == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert set(report["tiers"]) == {"pure_vector", "hybrid", "hybrid_rerank"}
    assert report["pure_vector_baseline"]["tier"] == "pure_vector"
    if before is not None:
        assert baseline.read_bytes() == before
