#!/usr/bin/env python3
"""
CHANGELOG 自动追加工具
用法: python update_changelog.py "变更描述"
"""

import sys
import os
from datetime import datetime
from pathlib import Path

CHANGELOG_PATH = Path(__file__).parent.parent / "CHANGELOG.md"

TEMPLATE = """
### {timestamp}

#### {category}
{category_desc}

- **文件**: `{files}`
- **问题**: {issue}
- **修复**: {fix}
"""

def get_timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M")

def get_date_header():
    return datetime.now().strftime("%Y-%m-%d")

def parse_args():
    args = sys.argv[1:]

    if len(args) < 1:
        print("用法: python update_changelog.py <变更描述>")
        print("示例: python update_changelog.py '修复了登录按钮无响应问题'")
        sys.exit(1)

    return " ".join(args)

def find_section_start(content, date_header):
    """找到指定日期 section 的开始位置"""
    lines = content.split("\n")
    for i, line in enumerate(lines):
        if line.strip() == f"## {date_header}":
            # 找到 section 后，跳过到 ### 已完成 之后
            for j in range(i + 1, len(lines)):
                if "### " in lines[j]:
                    return j
    return -1

def append_entry(entry_text):
    """追加新条目到 CHANGELOG"""
    content = CHANGELOG_PATH.read_text(encoding="utf-8")

    # 检查是否已存在该日期的 section
    date_header = get_date_header()

    if f"## {date_header}" in content:
        # 追加到现有 section
        section_start = find_section_start(content, date_header)
        if section_start > 0:
            lines = content.split("\n")
            # 在 ### 待完成 之前插入
            insert_pos = section_start
            for i in range(section_start, len(lines)):
                if "### 待完成" in lines[i]:
                    insert_pos = i
                    break
            lines.insert(insert_pos, entry_text)
            content = "\n".join(lines)
    else:
        # 创建新 section
        new_section = f"""
---

## {date_header}

{entry_text}
"""
        content += new_section

    CHANGELOG_PATH.write_text(content, encoding="utf-8")
    print(f"已追加到 CHANGELOG.md ({date_header})")

def main():
    description = parse_args()

    # 简化条目（可后续补充详细信息）
    entry = f"#### 新变更\n\n- {description}"

    append_entry(entry)

if __name__ == "__main__":
    main()
