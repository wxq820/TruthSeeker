#!/usr/bin/env python3
"""E1: 校验一条【信息冲突】标注是否符合严格格式。

用法：
    python scripts/validate_conflict_annotation.py --text "【信息冲突】..."
    python scripts/validate_conflict_annotation.py --file response.txt
"""

from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from rag.conflict_protocol import validate_annotation  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate conflict annotation format")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--text", help="annotation text to validate")
    group.add_argument("--file", help="UTF-8 file containing one annotation")
    args = parser.parse_args(argv)

    text = args.text if args.text is not None else pathlib.Path(args.file).read_text(encoding="utf-8")
    ok, annotation, error = validate_annotation(text)
    if ok and annotation is not None:
        print(f"PASS: 权威级={annotation.authority}, 采信={annotation.chosen}")
        return 0
    print(f"FAIL: {error}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
