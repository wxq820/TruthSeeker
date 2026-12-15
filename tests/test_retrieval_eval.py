"""D4: recall@5 评估管线测试（mock embedding，CI 不下载模型）。"""

import json
from pathlib import Path

from eval.retrieval_eval import build_report, evaluate, load_pairs, main
from rag.chunking import chunk_text
from rag.retriever import Retriever

ROOT = Path(__file__).resolve().parents[1]
PAIRS = ROOT / "data" / "eval" / "retrieval_pairs.json"


def test_pairs_are_realistic_and_cover_all_docs():
    pairs = load_pairs(PAIRS)
    assert 20 <= len(pairs) <= 30
    docs = {d for p in pairs for d in p["relevant_doc_ids"]}
    internal = {p.stem for p in (ROOT / "data" / "internal-docs").glob("*.md")}
    assert docs == internal, (docs ^ internal)
    # query 不是文档原句照抄：不含条款标志性的长片段
    assert not any("禁止使用" in p["query"] and "UUID v4" in p["query"] for p in pairs)
    assert all(p["query"] and p["relevant_doc_ids"] for p in pairs)


def _retriever(tmp_path):
    r = Retriever(persist_path=tmp_path / "chroma")
    r.ingest_chunks(chunk_text("# A\n\nUUID 资源标识符规范", doc_id="a", doc_name="A"))
    r.ingest_chunks(chunk_text("# B\n\n日志保留 90 天", doc_id="b", doc_name="B"))
    return r


def test_recall_computation_hit_and_miss(tmp_path):
    r = _retriever(tmp_path)
    pairs = [
        {"id": "q1", "query": "UUID 资源标识符", "relevant_doc_ids": ["a"]},
        {"id": "q2", "query": "量子力学波函数坍塌的实验观测方法", "relevant_doc_ids": ["missing"]},  # 故意错标：无相关文档
    ]
    result = evaluate(r, pairs, top_k=5)
    assert result["hits"] == 1
    assert result["recall_at_5"] == 0.5
    assert [d["hit"] for d in result["details"]] == [True, False]
    assert result["missed"] == ["q2"]
    assert all({"query", "relevant_doc_ids", "returned_doc_ids"} <= set(d) for d in result["details"])


def test_deterministic_rerun(tmp_path):
    """重跑结果一致（无随机性）。"""
    r = _retriever(tmp_path)
    pairs = load_pairs(PAIRS)[:5]
    a = evaluate(r, pairs)
    b = evaluate(r, pairs)
    assert a == b


def test_report_contains_config_and_honest_caveats(tmp_path):
    r = _retriever(tmp_path)
    pairs = [
        {"id": "q1", "query": "UUID", "relevant_doc_ids": ["a"]},
        {"id": "q2", "query": "无关内容", "relevant_doc_ids": ["missing"]},
    ]
    result = evaluate(r, pairs)
    report = build_report(result, retriever=r, pairs_path=PAIRS)
    assert report["tier"] == "pure_vector"
    assert report["config"]["embedder"].startswith("mock")
    assert report["config"]["embedder_dimension"] == 512
    assert report["config"]["random_seed"] is None
    assert report["below_target"] is True
    assert report["fallback_policy"]["executed"] == "none"
    assert any("mock" in c for c in report["caveats"])
    assert "待真实" in report["fallback_policy"]["honest_label"]
    assert len(report["details"]) == 2


def test_cli_writes_report(tmp_path):
    output = tmp_path / "recall.json"
    rc = main([
        "--pairs", str(PAIRS),
        "--output", str(output),
        "--persist", str(tmp_path / "chroma"),
        "--docs", str(ROOT / "data" / "internal-docs"),
    ])
    assert rc == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["total_queries"] >= 20
    assert 0.0 <= report["recall_at_5"] <= 1.0
    assert report["details"]


def test_pure_vector_baseline_report_kept():
    """D4 基线文件必须存在且为纯向量档，供 D6 三档对比。"""
    p = ROOT / "reports" / "recall_at_5_pure_vector.json"
    assert p.exists()
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["tier"] == "pure_vector"
    assert data["metric"] == "recall@5"
    assert data["total_queries"] >= 20
    assert "details" in data and "caveats" in data
