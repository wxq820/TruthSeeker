"""
D2: 摄入管道 —— 文档 → 切块 → 元数据 → 可入库中间结构。

增量更新：按 doc_id 去重，同 ID 重新摄入时段落级覆盖，其他文档不动。
存储默认 JSON 文件（D3 引入向量库后替换为向量库存储）。
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Protocol

try:  # 兼容 pytest（backend 在 sys.path）与 python -m backend.rag.ingest
    from rag.chunking import Chunk, chunk_markdown_file, chunk_text
except ImportError:  # pragma: no cover - 由 __main__ 入口触发
    from backend.rag.chunking import Chunk, chunk_markdown_file, chunk_text

logger = logging.getLogger("truthseeker.rag.ingest")


class ChunkStore(Protocol):
    """存储接口：D2 用 JSON 实现，D3 可换成向量库实现。"""

    def upsert(self, doc_id: str, chunks: List[Chunk]) -> None: ...
    def get(self, doc_id: str) -> List[Chunk]: ...
    def all(self) -> Dict[str, List[Chunk]]: ...


class JsonChunkStore:
    """JSON 文件存储：结构简单、可离线检查、可按 doc_id 覆盖。"""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._data: Dict[str, List[dict]] = {}
        if self.path.exists():
            try:
                self._data = json.loads(self.path.read_text(encoding="utf-8"))
            except (ValueError, UnicodeDecodeError, OSError) as exc:
                logger.warning("Failed to load chunk store %s: %s", self.path, exc)
                self._data = {}

    def upsert(self, doc_id: str, chunks: List[Chunk]) -> None:
        """段落级覆盖：只替换该 doc_id 的块。"""
        self._data[doc_id] = [c.to_dict() for c in chunks]
        self._save()

    def get(self, doc_id: str) -> List[Chunk]:
        return [Chunk.from_dict(d) for d in self._data.get(doc_id, [])]

    def all(self) -> Dict[str, List[Chunk]]:
        return {k: [Chunk.from_dict(d) for d in v] for k, v in self._data.items()}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self._data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


class InMemoryChunkStore:
    """测试用内存 store。"""

    def __init__(self) -> None:
        self._data: Dict[str, List[Chunk]] = {}

    def upsert(self, doc_id: str, chunks: List[Chunk]) -> None:
        self._data[doc_id] = list(chunks)

    def get(self, doc_id: str) -> List[Chunk]:
        return list(self._data.get(doc_id, []))

    def all(self) -> Dict[str, List[Chunk]]:
        return {k: list(v) for k, v in self._data.items()}


def ingest_file(
    path: str | Path,
    store: ChunkStore,
    doc_id: Optional[str] = None,
    version: str = "1.0",
    source_type: str = "internal",
) -> List[Chunk]:
    """摄入单个 Markdown 文件，返回写入的块。"""
    chunks = chunk_markdown_file(
        path, doc_id=doc_id, version=version, source_type=source_type
    )
    effective_id = doc_id or Path(path).stem
    store.upsert(effective_id, chunks)
    logger.info("Ingested %s: %d chunks", effective_id, len(chunks))
    return chunks


def ingest_directory(
    directory: str | Path,
    store: ChunkStore,
    version: str = "1.0",
    source_type: str = "internal",
) -> Dict[str, List[Chunk]]:
    """批量摄入目录下所有 .md 文件，返回 doc_id → chunks 映射。"""
    result: Dict[str, List[Chunk]] = {}
    for p in sorted(Path(directory).glob("*.md")):
        result[p.stem] = ingest_file(
            p, store, version=version, source_type=source_type
        )
    return result


def ingest_text(
    text: str,
    doc_id: str,
    store: ChunkStore,
    doc_name: str = "",
    version: str = "1.0",
    source_type: str = "internal",
) -> List[Chunk]:
    """摄入原始文本（用于测试或非文件来源）。"""
    chunks = chunk_text(
        text, doc_id=doc_id, doc_name=doc_name,
        version=version, source_type=source_type,
    )
    store.upsert(doc_id, chunks)
    return chunks
