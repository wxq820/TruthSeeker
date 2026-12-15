#!/usr/bin/env python3
"""D3: 真实摄入 CLI（本地 embedding，不调外网 API）。

用法：
    python -m backend.rag.ingest --docs data/internal-docs --persist data/chroma
    python -m backend.rag.ingest --docs data/internal-docs --embedder bge --store chroma

默认 mock embedding + local store（零依赖）；生产用 bge + chroma（需装 requirements-rag.txt）。
"""

import argparse
import sys
from pathlib import Path

try:
    from rag.chunking import chunk_markdown_file
    from rag.embedder import create_embedder
    from rag.vector_store import create_vector_store
except ImportError:
    from backend.rag.chunking import chunk_markdown_file
    from backend.rag.embedder import create_embedder
    from backend.rag.vector_store import create_vector_store


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest internal docs into local vector store")
    parser.add_argument("--docs", default="data/internal-docs", help="Directory of Markdown docs")
    parser.add_argument("--persist", default="data/chroma", help="Vector store persist path")
    parser.add_argument("--embedder", choices=["mock", "bge"], default="mock")
    parser.add_argument("--store", choices=["local", "chroma"], default="local")
    args = parser.parse_args()

    doc_dir = Path(args.docs)
    if not doc_dir.is_dir():
        print(f"Docs directory not found: {doc_dir}", file=sys.stderr)
        return 1

    embedder = create_embedder(args.embedder)
    store = create_vector_store(args.store, args.persist)
    total = 0
    for p in sorted(doc_dir.glob("*.md")):
        chunks = chunk_markdown_file(p)
        total += store.upsert(chunks, embedder)
        print(f"{p.stem}: {len(chunks)} chunks")
    print(f"Total: {total} chunks -> {args.persist} ({args.embedder}/{args.store})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
