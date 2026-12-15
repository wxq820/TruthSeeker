"""
D3: 检索接口 —— 统一 ingest + search，屏蔽 embedding/向量库实现差异。

默认组合：MockEmbedder + LocalVectorStore（零外网、零额外依赖）。
生产组合：BgeEmbedder + ChromaVectorStore（本地模型，本地持久化）。

两种组合都通过构造参数注入，测试无需下载模型。
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from rag.chunking import Chunk
from rag.embedder import Embedder, create_embedder
from rag.vector_store import VectorStore, create_vector_store

logger = logging.getLogger("truthseeker.rag.retriever")


class Retriever:
    """RAG 检索器。"""

    def __init__(
        self,
        embedder: Optional[Embedder] = None,
        store: Optional[VectorStore] = None,
        persist_path: str | Path = "data/chroma",
        embedder_kind: str = "mock",
        store_kind: str = "local",
    ) -> None:
        self.embedder = embedder or create_embedder(embedder_kind)
        self.store = store or create_vector_store(store_kind, persist_path)

    def ingest_chunks(self, chunks: List[Chunk]) -> int:
        """把切块写入向量库，返回写入块数。"""
        count = self.store.upsert(chunks, self.embedder)
        logger.info("Ingested %d chunks via %s/%s",
                    count, self.embedder.model_name, type(self.store).__name__)
        return count

    def ingest_directory(
        self, directory: str | Path, version: str = "1.0", source_type: str = "internal"
    ) -> Dict[str, int]:
        """摄入目录下所有 Markdown，返回 doc_id → 块数。"""
        from rag.ingest import InMemoryChunkStore
        from rag.ingest import ingest_directory as _ingest_directory

        staging = InMemoryChunkStore()
        by_doc = _ingest_directory(directory, staging, version, source_type)
        result = {}
        for doc_id, chunks in by_doc.items():
            result[doc_id] = self.ingest_chunks(chunks)
        return result

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """检索：结果含 doc_name / heading_path / start_char / end_char / score。"""
        return self.store.search(query, top_k, self.embedder)

    def count(self) -> int:
        return self.store.count()

    def clear(self) -> None:
        self.store.clear()
