#!/usr/bin/env python3
"""D1: 校验模拟企业文档的数量、字数、免责声明与冲突条款标记。

用法：python scripts/check_internal_docs.py
"""

from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOC_DIR = ROOT / "data" / "internal-docs"

DISCLAIMER_MARK = "免责声明"
CONFLICT_MARK = re.compile(r"反常识条款|[Cc]onflict|冲突提示")


def main() -> int:
    files = sorted(DOC_DIR.glob("*.md"))
    errors: list[str] = []

    if len(files) < 10:
        errors.append(f"只有 {len(files)} 篇文档，要求至少 10 篇")

    total_conflicts = 0
    for f in files:
        text = f.read_text(encoding="utf-8")
        n = len(text)
        if not 500 <= n <= 1000:
            errors.append(f"{f.name} 字数 {n} 不在 500-1000 范围")
        if DISCLAIMER_MARK not in text:
            errors.append(f"{f.name} 缺少免责声明头")
        marks = len(CONFLICT_MARK.findall(text))
        total_conflicts += marks
        if marks == 0:
            errors.append(f"{f.name} 缺少反常识/冲突条款标记")

    if total_conflicts < 3:
        errors.append(f"冲突条款标记共 {total_conflicts} 处，要求至少 3 处")

    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1

    print(f"OK: {len(files)} 篇文档，每篇 500-1000 字，共 {total_conflicts} 处冲突标记")
    return 0


if __name__ == "__main__":
    sys.exit(main())
