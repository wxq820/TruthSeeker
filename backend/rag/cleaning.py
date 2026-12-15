"""D6: 切块清洗 —— 去代码块围栏残留、去重复空行、表格转文本。

关键约束：清洗只影响入库检索用的 `search_text`，**绝不修改** Chunk 的
`content/start_char/end_char`；D5 的偏移还原仍严格对应原文。
"""

from __future__ import annotations

import re
from typing import Dict, List

_FENCE_RE = re.compile(r"^\s*```[^\n]*$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$")


def _table_row_to_text(line: str) -> str:
    """Markdown 表格行 → '字段: 值；字段: 值'。"""
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return "；".join(f"单元格{i+1}: {c}" for i, c in enumerate(cells) if c)


def clean_text(text: str) -> str:
    """清洗文本用于检索；保留原文语义，不改变字符偏移契约。"""
    out: List[str] = []
    in_fence = False
    empty_run = 0
    previous_was_table = False
    for line in text.splitlines():
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            # 代码块语言标记和围栏去掉，代码内容本身保留为可检索文本
            out.append(line)
            continue
        stripped = line.strip()
        if not stripped:
            empty_run += 1
            if empty_run <= 1 and out and out[-1] != "":
                out.append("")
            previous_was_table = False
            continue
        empty_run = 0
        if stripped.startswith("|") and stripped.endswith("|"):
            if _TABLE_SEP_RE.match(stripped):
                continue  # 表格分隔行无检索价值
            out.append(_table_row_to_text(stripped))
            previous_was_table = True
        else:
            if previous_was_table and out and out[-1] != "":
                out.append("")
            out.append(stripped)
            previous_was_table = False
    return "\n".join(out).strip()


def add_search_text(chunks: List) -> List[Dict]:
    """为每个 Chunk 生成清洗后的检索文本（不修改原 Chunk）。"""
    result = []
    for c in chunks:
        data = c.to_dict()
        data["search_text"] = clean_text(c.content)
        result.append(data)
    return result
