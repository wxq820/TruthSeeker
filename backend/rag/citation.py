"""D5: 段落级引用格式化与偏移还原。

引用格式（辩驳者提示词要求模型输出）：
    [REF doc_id:chunk_index:start_char:end_char|标题路径|原文摘录]
    [UNCERTAIN 未核实内容]
    [CONFLICT doc_id:chunk_index A版 vs doc_id:chunk_index B版]

格式化函数只输出可解析的结构；解析与还原严格按原文偏移，
若偏移不匹配则明确返回 None，不允许静默给出错误原文。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

_REF_RE = re.compile(r"\[REF\s+([^\]:]+):(\d+):(\d+):(\d+)\|([^\|]*)\|([^\]]*)\]")
_UNCERTAIN_RE = re.compile(r"\[UNCERTAIN([^\]]*)\]")
_CONFLICT_RE = re.compile(r"\[CONFLICT\s+([^\]]+)\]")


def format_citation(chunk: Dict[str, Any], quote: str = "") -> str:
    """从检索结果/Chunk dict 生成 [REF ...] 引用标记。"""
    doc_id = str(chunk.get("doc_id", ""))
    idx = int(chunk.get("chunk_index", 0))
    start = int(chunk.get("start_char", 0))
    end = int(chunk.get("end_char", 0))
    heading = str(chunk.get("heading_path", "")).replace("|", "/").replace("]", "")
    excerpt = quote or str(chunk.get("content", ""))[:60]
    excerpt = excerpt.replace("|", "/").replace("]", "")
    return f"[REF {doc_id}:{idx}:{start}:{end}|{heading}|{excerpt}]"


def format_uncertain(text: str) -> str:
    """标记未核实/存疑内容，前端以视觉区分展示。"""
    return f"[UNCERTAIN {text.replace(']', '')}]"


def format_conflict(parts: List[str]) -> str:
    """标记冲突的两版引用（阶段 E 预留）。"""
    return "[CONFLICT " + " vs ".join(p.replace("]", "") for p in parts) + "]"


def parse_citations(text: str) -> List[Dict[str, Any]]:
    """从发言文本中提取全部引用标记，保留在原文中的位置。"""
    results: List[Dict[str, Any]] = []
    for match in _REF_RE.finditer(text):
        doc_id, idx, start, end, heading, quote = match.groups()
        results.append({
            "kind": "ref",
            "doc_id": doc_id,
            "chunk_index": int(idx),
            "start_char": int(start),
            "end_char": int(end),
            "heading_path": heading,
            "quote": quote,
            "start_offset": match.start(),
            "end_offset": match.end(),
        })
    return results


def parse_uncertain(text: str) -> List[Dict[str, Any]]:
    """提取未核实标记。"""
    return [
        {"kind": "uncertain", "text": m.group(1).strip(), "start_offset": m.start(), "end_offset": m.end()}
        for m in _UNCERTAIN_RE.finditer(text)
    ]


def parse_conflicts(text: str) -> List[Dict[str, Any]]:
    """提取冲突标记。"""
    return [
        {"kind": "conflict", "text": m.group(1).strip(), "start_offset": m.start(), "end_offset": m.end()}
        for m in _CONFLICT_RE.finditer(text)
    ]


def restore_passage(doc_path: str | Path, start: int, end: int) -> Optional[str]:
    """按偏移从原文还原段落。越界或无法解码返回 None。"""
    if start < 0 or end < start:
        return None
    try:
        text = Path(doc_path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    if end > len(text):
        return None
    return text[start:end]


def verify_citation(citation: Dict[str, Any], doc_path: str | Path) -> bool:
    """校验引用偏移能还原原文，且摘录与原文一致（忽略首尾空白）。"""
    passage = restore_passage(doc_path, int(citation["start_char"]), int(citation["end_char"]))
    if passage is None:
        return False
    quote = str(citation.get("quote", "")).strip()
    return not quote or quote in passage


def citation_instruction() -> str:
    """注入辩驳者/终审者提示词的引用规范。"""
    return (
        "\n\n【内部文档引用规范】\n"
        "引用知识库内容时，必须在对应句子末尾附上段落级引用标记：\n"
        "[REF doc_id:chunk_index:start_char:end_char|标题路径|原文摘录]\n"
        "其中 doc_id、chunk_index、start_char、end_char、标题路径、原文摘录均取自检索结果，禁止编造。\n"
        "未核实或存疑的内容写成 [UNCERTAIN 原因]；两版规范冲突时写成 "
        "[CONFLICT 引用A vs 引用B]，不得静默择一。\n"
        "无法从检索结果找到依据时，明确说「知识库未收录，无法确认」，不要猜测。"
    )
