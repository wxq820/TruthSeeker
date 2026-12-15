"""D3: 本地 embedding 与向量库测试 —— 全程 mock，CI 不下载模型。"""

import pytest
from rag.chunking import chunk_text
from rag.embedder import BgeEmbedder, MockEmbedder, create_embedder
from rag.retriever import Retriever
from rag.vector_store import (
    ChromaVectorStore,
    LocalVectorStore,
    create_vector_store,
)


def test_mock_embedder_deterministic_and_normalized():
    e = MockEmbedder(dim=128)
    v1 = e.embed("API 资源标识符")
    v2 = e.embed("API 资源标识符")
    assert v1 == v2
    assert e.dimension == 128
    assert len(v1) == 128
    norm = sum(x * x for x in v1) ** 0.5
    assert abs(norm - 1.0) < 1e-5 or norm == 0.0


def test_mock_embedder_similar_text_similar_vector():
    e = MockEmbedder(dim=512)
    a = e.embed("API 资源标识符必须使用 UUID")
    b = e.embed("API 资源标识符必须使用 UUID 格式")
    c = e.embed("完全无关的数据库迁移流程说明")
    dot = sum(x * y for x, y in zip(a, b))
    dot_unrelated = sum(x * y for x, y in zip(a, c))
    assert dot > dot_unrelated


def test_mock_embedder_empty_text():
    e = MockEmbedder()
    assert e.embed("") == [0.0] * e.dimension


def test_create_embedder_factory():
    assert isinstance(create_embedder("mock"), MockEmbedder)
    assert isinstance(create_embedder("bge"), BgeEmbedder)
    with pytest.raises(ValueError):
        create_embedder("unknown")


def test_bge_embedder_lazy_no_download_on_construct():
    """构造 BgeEmbedder 不触发模型加载（CI 不下载模型）。"""
    e = BgeEmbedder(cache_dir="/tmp/models-not-exist")
    assert e.dimension == 512
    assert "bge-small-zh-v1.5" in e.model_name
    assert e._model is None  # 未加载


def test_local_store_upsert_and_search(tmp_path):
    store = LocalVectorStore(tmp_path / "v.json")
    embedder = MockEmbedder()
    chunks = chunk_text("# API 规范\n\n资源标识符必须用 UUID。\n\n## 分页\n\n使用游标分页。", doc_id="api", doc_name="API 规范")
    assert store.upsert(chunks, embedder) == len(chunks)
    assert store.count() == len(chunks)

    results = store.search("资源标识符", 2, embedder)
    assert len(results) == 2
    assert results[0]["doc_name"] == "API 规范"
    assert "start_char" in results[0]
    assert "end_char" in results[0]
    assert "heading_path" in results[0]
    assert "source_type" in results[0]


def test_local_store_upsert_replaces_same_doc_id(tmp_path):
    store = LocalVectorStore(tmp_path / "v.json")
    e = MockEmbedder()
    store.upsert(chunk_text("# D\n\na\n\nb\n\nc", doc_id="d"), e)
    n = store.count()
    store.upsert(chunk_text("# D\n\nnew", doc_id="d"), e)
    assert store.count() < n
    assert all(r["doc_id"] == "d" for r in store.search("new", 5, e))


def test_local_store_persists_and_reloads(tmp_path):
    path = tmp_path / "vectors.json"
    e = MockEmbedder()
    store = LocalVectorStore(path)
    store.upsert(chunk_text("# Doc\n\ncontent here", doc_id="doc1"), e)

    reloaded = LocalVectorStore(path)
    assert reloaded.count() == store.count()
    results = reloaded.search("content", 3, e)
    assert results and results[0]["doc_id"] == "doc1"


def test_local_store_corrupt_file_recovers(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("not json", encoding="utf-8")
    store = LocalVectorStore(path)
    assert store.count() == 0


def test_local_store_clear(tmp_path):
    store = LocalVectorStore(tmp_path / "v.json")
    store.upsert(chunk_text("x", doc_id="d"), MockEmbedder())
    store.clear()
    assert store.count() == 0
    assert LocalVectorStore(tmp_path / "v.json").count() == 0


def test_chroma_store_missing_dependency_graceful():
    """chromadb 缺失时给出明确错误，而不是 ImportError 堆栈。"""
    store = ChromaVectorStore()
    with pytest.raises(RuntimeError, match="chromadb"):
        store.count()


def test_create_vector_store_factory(tmp_path):
    assert isinstance(create_vector_store("local", tmp_path), LocalVectorStore)
    assert isinstance(create_vector_store("chroma", tmp_path), ChromaVectorStore)
    with pytest.raises(ValueError):
        create_vector_store("unknown", tmp_path)


def test_retriever_ingest_real_docs_and_search(tmp_path):
    """真实 D1 文档 + mock embedding：10 篇入库，块数合理，检索字段齐全。"""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    r = Retriever(persist_path=tmp_path / "chroma")
    counts = r.ingest_directory(root / "data" / "internal-docs")
    assert len(counts) == 10
    assert all(5 <= n <= 25 for n in counts.values()), counts

    results = r.search("API 资源标识符应该用什么格式", top_k=5)
    assert len(results) == 5
    for item in results:
        assert {"doc_name", "heading_path", "start_char", "end_char", "score"} <= set(item)
        assert item["start_char"] < item["end_char"]
    r.clear()


def test_retriever_injected_components(tmp_path):
    """注入自定义 embedder/store，零下载。"""
    e = MockEmbedder(dim=64)
    s = LocalVectorStore(tmp_path / "v.json")
    r = Retriever(embedder=e, store=s)
    r.ingest_chunks(chunk_text("# T\n\nhello world", doc_id="t", doc_name="T"))
    assert r.count() == 2  # 标题块 + 正文块
    assert r.search("hello", 1)[0]["doc_name"] == "T"
