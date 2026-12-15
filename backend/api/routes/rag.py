"""D5: 内部文档检索与段落查看 API（供前端引用跳转使用）。

默认使用 mock embedding + 本地向量库（零外网）；文档路径固定为
data/internal-docs/，只允许访问该目录下的 .md 文件，防止路径穿越。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException, Query

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))

from rag.citation import restore_passage  # noqa: E402
from rag.retriever import Retriever  # noqa: E402

router = APIRouter()

DOCS_DIR = ROOT / "data" / "internal-docs"
_retriever: Retriever | None = None


def _get_retriever() -> Retriever:
    global _retriever
    if _retriever is None:
        r = Retriever(persist_path=ROOT / "data" / "chroma-api")
        r.ingest_directory(DOCS_DIR)
        _retriever = r
    return _retriever


def _doc_path(doc_id: str) -> Path:
    if not doc_id or "/" in doc_id or "\\" in doc_id or ".." in doc_id:
        raise HTTPException(status_code=400, detail="Invalid doc_id")
    path = (DOCS_DIR / f"{doc_id}.md").resolve()
    if not path.is_relative_to(DOCS_DIR.resolve()) or not path.is_file():
        raise HTTPException(status_code=404, detail="Document not found")
    return path


@router.get("/documents/{doc_id}")
async def get_document(doc_id: str) -> Dict[str, Any]:
    """返回文档原文，供前端查看并高亮引用段落。"""
    path = _doc_path(doc_id)
    return {"doc_id": doc_id, "doc_name": path.stem, "content": path.read_text(encoding="utf-8")}


@router.get("/documents/{doc_id}/passage")
async def get_passage(
    doc_id: str,
    start_char: int = Query(..., ge=0),
    end_char: int = Query(..., ge=0),
) -> Dict[str, Any]:
    """按字符偏移返回原文段落；越界返回 400。"""
    passage = restore_passage(_doc_path(doc_id), start_char, end_char)
    if passage is None:
        raise HTTPException(status_code=400, detail="Invalid char range")
    return {
        "doc_id": doc_id,
        "start_char": start_char,
        "end_char": end_char,
        "content": passage,
    }


@router.get("/search")
async def search(q: str = Query(..., min_length=1), top_k: int = Query(5, ge=1, le=20)) -> List[Dict[str, Any]]:
    """调试/演示用检索端点；返回带溯源字段的结果。"""
    return _get_retriever().search(q, top_k=top_k)
