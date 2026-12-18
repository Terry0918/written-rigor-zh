#!/usr/bin/env python3
"""记录和统计确认有效的改写，只使用 Python 标准库。

默认写入技能目录下 personal/expression-library.local.md，也可用环境变量
WRITTEN_RIGOR_HOME 或 --library 指定。该文件属于本地工作资料，不要提交到
公共仓库；对外分享前删除客户名称、金额、案情和其他未公开信息。
"""

from __future__ import annotations

import argparse
from collections import Counter
import datetime
import os
from pathlib import Path
import re
import sys


LIBRARY_FILENAME = "expression-library.local.md"

CATEGORIES = [
    "句内连接",
    "句间承接",
    "压缩",
    "用词",
    "法言法语",
    "公文格式",
    "事实限定",
    "其他",
]
HEADERS = ["日期", "原句", "改句", "类别", "问题", "改写理由", "文种", "出处"]
NEW_FILE = """# 个人表达库

记录确认有效的改法。此文件只留本地，不提交到公共仓库。

## 条目

| 日期 | 原句 | 改句 | 类别 | 问题 | 改写理由 | 文种 | 出处 |
| --- | --- | --- | --- | --- | --- | --- | --- |
"""


def default_library_path() -> Path:
    env = os.environ.get("WRITTEN_RIGOR_HOME", "").strip()
    home = Path(env).expanduser() if env else Path(__file__).resolve().parents[1] / "personal"
    return home / LIBRARY_FILENAME


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass


def clean_cell(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").replace("|", "／")).strip()


def read_rows(text: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != len(HEADERS) or cells == HEADERS:
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        rows.append(dict(zip(HEADERS, cells)))
    return rows


def render_stats(path: Path) -> str:
    rows = read_rows(path.read_text(encoding="utf-8")) if path.exists() else []
    lines = [f"表达库：{path.name}，共 {len(rows)} 条"]
    counts = Counter(row["类别"] for row in rows)
    for category in CATEGORIES + sorted(key for key in counts if key not in CATEGORIES):
        if counts.get(category):
            lines.append(f"  {category}：{counts[category]} 条")
    issues = Counter()
    for row in rows:
        for issue in re.split(r"[，、；;／/]", row["问题"]):
            item = issue.strip()
            if item:
                issues[item] += 1
    repeated = [(item, count) for item, count in issues.most_common(5) if count > 1]
    if repeated:
        lines.append("  反复出现的问题：" + "；".join(f"{item}×{count}" for item, count in repeated))
    if len(rows) >= 20:
        lines.append("  已积累 20 条以上，可归纳本项目常见问题，并回查是否改过头。")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    parser = argparse.ArgumentParser(description="记录或统计本项目确认有效的改写。")
    parser.add_argument("--orig", help="修改前的原句。")
    parser.add_argument("--revised", help="确认后的改句；整句删除可写“删”。")
    parser.add_argument("--category", choices=CATEGORIES, help="改写类别。")
    parser.add_argument("--issue", default="", help="问题简述，多项可用顿号分隔。")
    parser.add_argument("--reason", help="改写理由。")
    parser.add_argument("--genre", default="", help="文种，例如通知、合同、法律意见。")
    parser.add_argument("--source", default="", help="出处，例如文件名和位置。")
    parser.add_argument("--date", default=datetime.date.today().isoformat(), help="记录日期。")
    parser.add_argument(
        "--library",
        type=Path,
        default=None,
        help="本地表达库路径，默认技能目录下 personal/expression-library.local.md。",
    )
    parser.add_argument("--stats", action="store_true", help="只查看统计。")
    args = parser.parse_args(argv)

    library = args.library if args.library else default_library_path()
    if args.stats:
        print(render_stats(library))
        return 0
    missing = [
        name
        for name, value in (
            ("--orig", args.orig),
            ("--revised", args.revised),
            ("--category", args.category),
            ("--reason", args.reason),
        )
        if not value
    ]
    if missing:
        parser.error("记录一条至少需要：" + "、".join(missing))
    if not library.exists():
        library.parent.mkdir(parents=True, exist_ok=True)
        library.write_text(NEW_FILE, encoding="utf-8")
    text = library.read_text(encoding="utf-8")
    row = "| " + " | ".join(
        clean_cell(value)
        for value in (
            args.date,
            args.orig,
            args.revised,
            args.category,
            args.issue,
            args.reason,
            args.genre,
            args.source,
        )
    ) + " |"
    if row in text:
        print("这一条已经记录过，未重复写入。")
    else:
        library.write_text(text.rstrip("\n") + "\n" + row + "\n", encoding="utf-8")
        print(f"已记录：{clean_cell(args.orig)} → {clean_cell(args.revised)}")
    print(render_stats(library))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
