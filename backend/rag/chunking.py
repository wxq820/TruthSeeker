"""
D2: 文档切块 —— 按 Markdown 空行分块，保留精确字符偏移。

设计约束：
  - content 必须是原文精确子串：full_text[start_char:end_char] == content
  - heading_path 记录 Markdown 标题层级（如 "资源标识符 > 格式要求"）
  - 超长段落按句子边界二次切分，切分后仍保持偏移精确
  - 不做结构感知调优（真实企业落地再升级）
"""

import logging
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("truthseeker.rag.chunking")

# 空行分隔（允许行内空白）
_BLANK_LINE_RE = re.compile(r"\n[ \t]*\n")
# Markdown ATX 标题（# ~ ######）
_HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*\s*$")
# 句子边界（中文句号/问号/叹号 + 英文句号，后接空白）
_SENTENCE_BOUNDARY_RE = re.compile(r"(?<=[。！？.!?])\s+")

DEFAULT_MAX_CHARS = 800
DEFAULT_MIN_CHARS = 0  # 默认不合并，避免小块连锁吞并；需要时显式开启


@dataclass
class Chunk:
    """一个可入库的段落块。字段与 EXECUTION_PLAN D2 元数据一致。"""

    doc_id: str
    doc_name: str
    version: str
    chunk_index: int
    start_char: int
    end_char: int
    heading_path: str
    source_type: str
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Chunk":
        fields = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in data.items() if k in fields})


def _heading_path_at(
    heading_stack: List[tuple], char_pos: int
) -> str:
    """根据当前标题栈构造 heading_path。heading_stack: [(level, title), ...]"""
    return " > ".join(title for _, title in heading_stack if title)


def _split_oversized(
    text: str, start: int, max_chars: int
) -> List[tuple]:
    """超长段落按句子边界切分，返回 [(subtext, absolute_start), ...]。

    始终返回原文精确子串；即使句子边界不理想也按 max_chars 硬切。
    """
    if len(text) <= max_chars:
        return [(text, start)]

    pieces: List[tuple] = []
    pos = 0
    while pos < len(text):
        remaining = len(text) - pos
        if remaining <= max_chars:
            pieces.append((text[pos:], start + pos))
            break

        window = text[pos:pos + max_chars]
        # 在窗口内找最后一个句子边界
        boundaries = list(_SENTENCE_BOUNDARY_RE.finditer(window))
        if boundaries:
            cut = boundaries[-1].end()
        else:
            cut = max_chars
        if cut <= 0:
            cut = max_chars
        pieces.append((text[pos:pos + cut], start + pos))
        pos += cut
    return pieces


def chunk_text(
    text: str,
    doc_id: str,
    doc_name: str = "",
    version: str = "1.0",
    source_type: str = "internal",
    max_chars: int = DEFAULT_MAX_CHARS,
    min_chars: int = DEFAULT_MIN_CHARS,
) -> List[Chunk]:
    """把文本切成 Chunk 列表，保留精确 start/end 偏移与标题层级。

    Args:
        text: 原文（必须能按偏移精确还原）
        doc_id: 文档 ID（来自文件名）
        doc_name: 文档标题
        version: 版本号
        source_type: internal / official / web
        max_chars: 单块上限；超过则按句子边界二次切分
        min_chars: 过小块与后一块合并的阈值（0 表示不合并）

    Returns:
        Chunk 列表；空文本返回 []
    """
    if not text or not text.strip():
        return []

    chunks: List[Chunk] = []
    heading_stack: List[tuple] = []  # [(level, title)]

    # 用 finditer 定位每个非空行块，保留绝对偏移
    cursor = 0
    for match in _BLANK_LINE_RE.finditer(text):
        segment_start = cursor
        segment_end = match.start()
        if segment_end > segment_start:
            _emit_segment(
                text[segment_start:segment_end], segment_start,
                heading_stack, chunks, doc_id, doc_name, version,
                source_type, max_chars,
            )
        # 空行本身跳过
        cursor = match.end()
    if cursor < len(text):
        _emit_segment(
            text[cursor:], cursor,
            heading_stack, chunks, doc_id, doc_name, version,
            source_type, max_chars,
        )

    if min_chars > 0:
        chunks = _merge_tiny_chunks(chunks, text, min_chars)

    for idx, chunk in enumerate(chunks):
        chunk.chunk_index = idx
    return chunks


def _emit_segment(
    segment: str,
    start: int,
    heading_stack: List[tuple],
    chunks: List[Chunk],
    doc_id: str,
    doc_name: str,
    version: str,
    source_type: str,
    max_chars: int,
) -> None:
    """处理一个空行分隔的段落：更新标题栈、按超长切分、生成 Chunk。"""
    # 段落可能含多行且中间有标题；逐行处理标题，但整体按段落切块
    lines = segment.split("\n")
    for line in lines:
        hm = _HEADING_RE.match(line)
        if hm:
            level, title = len(hm.group(1)), hm.group(2).strip()
            # 弹出同级或更深标题
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, title))

    heading_path = _heading_path_at(heading_stack, start)
    for subtext, abs_start in _split_oversized(segment, start, max_chars):
        chunks.append(Chunk(
            doc_id=doc_id,
            doc_name=doc_name,
            version=version,
            chunk_index=0,  # 之后统一编号
            start_char=abs_start,
            end_char=abs_start + len(subtext),
            heading_path=heading_path,
            source_type=source_type,
            content=subtext,
        ))


def _merge_tiny_chunks(
    chunks: List[Chunk], full_text: str, min_chars: int
) -> List[Chunk]:
    """把过小的块并入相邻块（仅在原文中连续时合并，保证偏移可还原）。"""
    if not chunks:
        return chunks
    merged: List[Chunk] = []
    for chunk in chunks:
        if (
            merged
            and len(chunk.content.strip()) < min_chars
            and chunk.start_char >= merged[-1].end_char
            # 两块之间只能是空白（空行），保证合并后仍是原文连续子串
            and not full_text[merged[-1].end_char:chunk.start_char].strip()
        ):
            prev = merged[-1]
            new_content = full_text[prev.start_char:chunk.end_char]
            merged[-1] = Chunk(
                doc_id=chunk.doc_id,
                doc_name=chunk.doc_name,
                version=chunk.version,
                chunk_index=prev.chunk_index,
                start_char=prev.start_char,
                end_char=chunk.end_char,
                heading_path=prev.heading_path,
                source_type=chunk.source_type,
                content=new_content,
                metadata={**prev.metadata, **chunk.metadata},
            )
        else:
            merged.append(chunk)
    return merged


def chunk_markdown_file(
    path: str | Path,
    doc_id: Optional[str] = None,
    version: str = "1.0",
    source_type: str = "internal",
    max_chars: int = DEFAULT_MAX_CHARS,
) -> List[Chunk]:
    """从 Markdown 文件读取并切块；doc_id 默认取文件名（去扩展名）。"""
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError) as exc:
        logger.warning("Failed to read %s: %s", p, exc)
        return []

    # 第一行的 # 标题作为 doc_name（若有）
    first_line = text.split("\n", 1)[0].strip()
    hm = _HEADING_RE.match(first_line)
    doc_name = hm.group(2).strip() if hm else p.stem

    return chunk_text(
        text,
        doc_id=doc_id or p.stem,
        doc_name=doc_name,
        version=version,
        source_type=source_type,
        max_chars=max_chars,
    )
