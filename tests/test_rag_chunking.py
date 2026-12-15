"""D2: 切块与增量摄入测试。"""

from rag.chunking import chunk_markdown_file, chunk_text
from rag.ingest import (
    InMemoryChunkStore,
    JsonChunkStore,
    ingest_directory,
    ingest_file,
    ingest_text,
)


def test_offsets_restore_original_text():
    """核心断言：full_text[start:end] == chunk.content。"""
    text = "# 标题\n\n第一段内容。\n\n第二段内容。\n\n## 子标题\n\n第三段内容。"
    chunks = chunk_text(text, doc_id="d1")
    assert len(chunks) >= 4
    for c in chunks:
        assert text[c.start_char:c.end_char] == c.content
    assert chunks[0].start_char == 0
    assert chunks[-1].end_char == len(text)


def test_heading_path_records_hierarchy():
    text = (
        "# API 设计规范\n\n"
        "## 资源标识符\n\n"
        "### 格式要求\n\n"
        "必须使用 UUID。\n\n"
        "## 分页\n\n"
        "使用游标。"
    )
    chunks = chunk_text(text, doc_id="api")
    paths = {c.heading_path for c in chunks}
    assert "API 设计规范 > 资源标识符 > 格式要求" in paths
    assert "API 设计规范 > 分页" in paths
    # 回到同级标题后不应残留更深层级
    for c in chunks:
        if "分页" in c.heading_path:
            assert "格式要求" not in c.heading_path


def test_metadata_fields_present():
    chunks = chunk_text("# Doc\n\nbody", doc_id="d1", doc_name="Doc", version="2.1", source_type="web")
    assert len(chunks) == 2
    c = chunks[0]
    assert c.doc_id == "d1"
    assert c.doc_name == "Doc"
    assert c.version == "2.1"
    assert c.source_type == "web"
    assert c.chunk_index == 0
    assert c.start_char == 0 and c.end_char > 0


def test_chunk_index_sequential():
    chunks = chunk_text("a\n\nb\n\nc", doc_id="d")
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))


def test_empty_document():
    assert chunk_text("", doc_id="d") == []
    assert chunk_text("   \n\n  ", doc_id="d") == []


def test_oversized_paragraph_split_keeps_offsets():
    """超长段落按句子边界二次切分，每块仍可精确还原。"""
    sentence = "这是一句完整的中文句子，用于测试切分边界。"
    text = "## 长段落\n\n" + (sentence * 60)  # 约 1500 字
    chunks = chunk_text(text, doc_id="long", max_chars=300)
    assert len(chunks) > 1
    for c in chunks:
        assert text[c.start_char:c.end_char] == c.content
        assert len(c.content) <= 300


def test_oversized_no_sentence_boundary_hard_split():
    """无句子边界时也硬切，偏移精确。"""
    text = "x" * 1000
    chunks = chunk_text(text, doc_id="long", max_chars=200)
    assert len(chunks) == 5
    assert "".join(c.content for c in chunks) == text
    for c in chunks:
        assert text[c.start_char:c.end_char] == c.content


def test_min_chars_merge_adjacent():
    text = "# D\n\n短\n\n这是一段足够长的正文内容用于测试小塊合并逻辑是否正常工作。"
    chunks = chunk_text(text, doc_id="d", min_chars=10)
    # "短" 应被合并进后一块
    assert not any(c.content.strip() == "短" for c in chunks)
    for c in chunks:
        assert text[c.start_char:c.end_char] == c.content


def test_real_internal_doc_offsets():
    """真实 D1 文档：所有块可还原原文。"""
    from pathlib import Path

    p = Path(__file__).resolve().parents[1] / "data" / "internal-docs" / "01-api-design.md"
    chunks = chunk_markdown_file(p)
    text = p.read_text(encoding="utf-8")
    assert len(chunks) >= 10
    assert all(text[c.start_char:c.end_char] == c.content for c in chunks)
    assert any(c.source_type == "internal" for c in chunks)


def test_incremental_upsert_by_doc_id():
    """同 doc_id 重摄入：该文档块数正确，其他文档不受影响。"""
    store = InMemoryChunkStore()
    ingest_text("# A\n\na1\n\na2", "a", store)
    ingest_text("# B\n\nb1", "b", store)
    assert len(store.get("a")) == 3
    assert len(store.get("b")) == 2

    # 重新摄入 a，内容变短
    ingest_text("# A\n\nnew content", "a", store)
    assert len(store.get("a")) == 2
    assert len(store.get("b")) == 2  # b 不受影响
    assert "new content" in store.get("a")[-1].content


def test_ingest_directory_all_docs(tmp_path):
    (tmp_path / "x.md").write_text("# X\n\ncontent x", encoding="utf-8")
    (tmp_path / "y.md").write_text("# Y\n\ncontent y", encoding="utf-8")
    store = InMemoryChunkStore()
    result = ingest_directory(tmp_path, store)
    assert set(result) == {"x", "y"}
    assert set(store.all()) == {"x", "y"}


def test_json_store_roundtrip(tmp_path):
    store = JsonChunkStore(tmp_path / "chunks.json")
    ingest_text("# D\n\nbody", "d", store)
    reloaded = JsonChunkStore(tmp_path / "chunks.json")
    chunks = reloaded.get("d")
    assert len(chunks) == 2
    assert chunks[1].content == "body"
    assert chunks[1].doc_id == "d"


def test_json_store_corrupt_file_recovers(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("not json", encoding="utf-8")
    store = JsonChunkStore(p)
    assert store.all() == {}
    ingest_text("x", "d", store)
    assert len(store.get("d")) == 1


def test_ingest_file_with_explicit_id(tmp_path):
    p = tmp_path / "raw.md"
    p.write_text("# Doc\n\nbody", encoding="utf-8")
    store = InMemoryChunkStore()
    chunks = ingest_file(p, store, doc_id="custom-id")
    assert all(c.doc_id == "custom-id" for c in chunks)
    assert len(store.get("custom-id")) == 2
