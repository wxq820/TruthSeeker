"""
D3: 向量库封装 —— 嵌入式持久化，零运维，全链路不外网。

两种实现：
  - LocalVectorStore: numpy + JSON 文件，零额外依赖，CI 可跑
  - ChromaVectorStore: chromadb 持久化（可选依赖，懒加载）

检索结果统一含溯源字段：doc_name / heading_path / start_char / end_char。
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol

import numpy as np
from rag.chunking import Chunk
from rag.embedder import Embedder

logger = logging.getLogger("truthseeker.rag.vector_store")

DEFAULT_COLLECTION = "truthseeker_internal"


class VectorStore(Protocol):
    """向量库接口。"""

    def upsert(self, chunks: List[Chunk], embedder: Embedder) -> int: ...
    def search(self, query: str, top_k: int, embedder: Embedder) -> List[Dict[str, Any]]: ...
    def count(self) -> int: ...
    def clear(self) -> None: ...


def _result_from_chunk(chunk: Chunk, score: float) -> Dict[str, Any]:
    """统一检索结果结构（D4/D5/E 阶段共用）。"""
    return {
        "doc_id": chunk.doc_id,
        "doc_name": chunk.doc_name,
        "version": chunk.version,
        "chunk_index": chunk.chunk_index,
        "start_char": chunk.start_char,
        "end_char": chunk.end_char,
        "heading_path": chunk.heading_path,
        "source_type": chunk.source_type,
        "content": chunk.content,
        "score": float(score),
    }


class LocalVectorStore:
    """基于 numpy + JSON 的嵌入式向量库。

    持久化到单个 JSON 文件（向量以 list 存储），重启后可重新加载。
    余弦相似度检索，无需 chromadb/FAISS。适合本项目规模（10 篇文档 ≈ 200 块）。
    """

    def __init__(self, persist_path: str | Path = "data/chroma/local_vectors.json") -> None:
        self.path = Path(persist_path)
        self._records: Dict[str, Dict[str, Any]] = {}  # key -> {chunk, vector}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            for key, item in data.get("records", {}).items():
                self._records[key] = {
                    "chunk": Chunk.from_dict(item["chunk"]),
                    "vector": item["vector"],
                }
        except (ValueError, KeyError, OSError, UnicodeDecodeError) as exc:
            logger.warning("Failed to load vector store %s: %s", self.path, exc)
            self._records = {}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "records": {
                key: {"chunk": item["chunk"].to_dict(), "vector": item["vector"]}
                for key, item in self._records.items()
            },
        }
        self.path.write_text(
            json.dumps(payload, ensure_ascii=False), encoding="utf-8"
        )

    @staticmethod
    def _key(chunk: Chunk) -> str:
        return f"{chunk.doc_id}::{chunk.chunk_index}::{chunk.start_char}"

    def upsert(self, chunks: List[Chunk], embedder: Embedder) -> int:
        """写入/覆盖块；同 doc_id 的旧块先删除（段落级覆盖）。"""
        if not chunks:
            return 0
        doc_ids = {c.doc_id for c in chunks}
        for key in list(self._records):
            if self._records[key]["chunk"].doc_id in doc_ids:
                del self._records[key]

        vectors = embedder.embed_batch([c.content for c in chunks])
        for chunk, vec in zip(chunks, vectors):
            self._records[self._key(chunk)] = {"chunk": chunk, "vector": vec}
        self._save()
        return len(chunks)

    def search(self, query: str, top_k: int, embedder: Embedder) -> List[Dict[str, Any]]:
        if not self._records:
            return []
        q = np.asarray(embedder.embed(query), dtype=np.float32)
        q_norm = float(np.linalg.norm(q))
        if q_norm == 0:
            return []

        scored: List[tuple] = []
        for item in self._records.values():
            v = np.asarray(item["vector"], dtype=np.float32)
            v_norm = float(np.linalg.norm(v))
            score = float(np.dot(q, v) / (q_norm * v_norm)) if v_norm > 0 else 0.0
            scored.append((score, item["chunk"]))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [_result_from_chunk(chunk, score) for score, chunk in scored[:max(0, top_k)]]

    def count(self) -> int:
        return len(self._records)

    def all_chunks(self) -> List[Chunk]:
        """D6: 返回全部已入库块（供 BM25 混合检索使用，不暴露向量）。"""
        return [item["chunk"] for item in self._records.values()]

    def clear(self) -> None:
        self._records = {}
        self._save()


class ChromaVectorStore:
    """chromadb 持久化实现（可选依赖，实例化时才 import）。"""

    def __init__(
        self,
        persist_path: str | Path = "data/chroma",
        collection_name: str = DEFAULT_COLLECTION,
    ) -> None:
        self.path = Path(persist_path)
        self.collection_name = collection_name
        self._client = None
        self._collection = None
        self._load_error: Optional[str] = None

    def _ensure_collection(self) -> None:
        if self._collection is not None:
            return
        if self._load_error:
            raise RuntimeError(self._load_error)
        try:
            import chromadb
        except ImportError as exc:
            self._load_error = (
                "chromadb 未安装；请 pip install 'chromadb>=0.5,<0.6' "
                "或使用 LocalVectorStore"
            )
            raise RuntimeError(self._load_error) from exc

        try:
            self._client = chromadb.PersistentClient(path=str(self.path))
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name
            )
        except Exception as exc:  # noqa: BLE001 - chromadb API 版本差异需降级提示
            self._load_error = f"chromadb 初始化失败: {exc}"
            raise RuntimeError(self._load_error) from exc

    def upsert(self, chunks: List[Chunk], embedder: Embedder) -> int:
        if not chunks:
            return 0
        self._ensure_collection()
        # 同 doc_id 段落级覆盖
        self._collection.delete(where={"doc_id": {"$in": list({c.doc_id for c in chunks})}})
        vectors = embedder.embed_batch([c.content for c in chunks])
        self._collection.add(
            ids=[f"{c.doc_id}::{c.chunk_index}::{c.start_char}" for c in chunks],
            embeddings=vectors,
            documents=[c.content for c in chunks],
            metadatas=[{
                "doc_id": c.doc_id,
                "doc_name": c.doc_name,
                "version": c.version,
                "chunk_index": c.chunk_index,
                "start_char": c.start_char,
                "end_char": c.end_char,
                "heading_path": c.heading_path,
                "source_type": c.source_type,
            } for c in chunks],
        )
        return len(chunks)

    def search(self, query: str, top_k: int, embedder: Embedder) -> List[Dict[str, Any]]:
        self._ensure_collection()
        if self._collection.count() == 0:
            return []
        result = self._collection.query(
            query_embeddings=[embedder.embed(query)],
            n_results=min(top_k, self._collection.count()),
            include=["metadatas", "documents", "distances"],
        )
        out: List[Dict[str, Any]] = []
        metadatas = (result.get("metadatas") or [[]])[0]
        documents = (result.get("documents") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        for meta, doc, dist in zip(metadatas, documents, distances):
            out.append({
                "doc_id": meta.get("doc_id", ""),
                "doc_name": meta.get("doc_name", ""),
                "version": meta.get("version", "1.0"),
                "chunk_index": meta.get("chunk_index", 0),
                "start_char": meta.get("start_char", 0),
                "end_char": meta.get("end_char", 0),
                "heading_path": meta.get("heading_path", ""),
                "source_type": meta.get("source_type", "internal"),
                "content": doc,
                "score": float(1.0 - dist),  # chromadb 默认 L2/cosine distance
            })
        return out

    def count(self) -> int:
        self._ensure_collection()
        return self._collection.count()

    def clear(self) -> None:
        self._ensure_collection()
        self._client.delete_collection(self.collection_name)
        self._collection = None


def create_vector_store(
    kind: str = "local", persist_path: str | Path = "data/chroma"
) -> VectorStore:
    """工厂：kind = 'local'（默认，零依赖）或 'chroma'。"""
    if kind == "local":
        return LocalVectorStore(Path(persist_path) / "local_vectors.json")
    if kind == "chroma":
        return ChromaVectorStore(persist_path)
    raise ValueError(f"unknown vector store kind: {kind!r}")
