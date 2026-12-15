#!/usr/bin/env python3
"""离线回放 Agent 决策轨迹（C7）。

从数据库或导出的 JSON 读取 trace，按 seq 重现决策路径。
不调用任何模型 —— 纯离线，用于复盘"agent 当时在想什么"。

用法：
    python scripts/replay_trace.py <task_id>              # 从 DB 读
    python scripts/replay_trace.py --file trace.json      # 从导出文件读
    python scripts/replay_trace.py <task_id> --json       # 输出原始 JSON
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from core.trace import replay_trace  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Replay agent decision trace")
    parser.add_argument("task_id", nargs="?", help="Task ID in the database")
    parser.add_argument("--file", help="Read trace JSON from file instead of DB")
    parser.add_argument("--json", action="store_true", help="Output raw JSON")
    args = parser.parse_args()

    if args.file:
        data = json.loads(Path(args.file).read_text(encoding="utf-8"))
        events = data.get("events", data) if isinstance(data, dict) else data
    elif args.task_id:
        from db.database import get_db

        events = get_db().get_task_trace(args.task_id)
    else:
        parser.error("provide task_id or --file")

    if not events:
        print("No trace events found.", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps(events, ensure_ascii=False, indent=2))
    else:
        print(replay_trace(events))


if __name__ == "__main__":
    main()
