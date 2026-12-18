#!/usr/bin/env python3
"""个人素材库：读取使用者自己的文稿和词库，生成本地文风档案。

默认素材库目录为技能目录下的 personal/，也可用 WRITTEN_RIGOR_HOME 指定。
所有内容只留在本地，不提交公共仓库。仅使用 Python 标准库。
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import datetime as dt
import hashlib
import io
import json
import os
from pathlib import Path
import re
import statistics
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import flow_check
import lint_text
import log_expression


VERSION = "1.8.0"
DEFAULT_HOME = SKILL_ROOT / "personal"

CORPUS_SUFFIXES = {
    ".txt",
    ".md",
    ".markdown",
    ".html",
    ".htm",
    ".csv",
    ".tsv",
    ".docx",
    ".pptx",
    ".xlsx",
}
DATABASE_SUFFIXES = {".md", ".markdown", ".txt", ".json", ".csv", ".tsv"}
SKIP_NAMES = {"readme.md", "readme.txt", "使用说明.md", "词库模板.md"}

PROFILE_FILENAME = "style-profile.md"
SAMPLES_FILENAME = "voice-samples.md"
INDEX_FILENAME = "corpus-index.json"
GUIDE_FILENAME = "使用说明.md"
TEMPLATE_FILENAME = "词库模板.md"

MAX_FILES = 200
MAX_FILE_MB = 5.0

SENTENCE_RE = re.compile(r"[^。！？!?\n]+(?:[。！？!?]+[”’」』）)]*)?")
HAN_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
HAN_CHAR_RE = re.compile(r"[\u4e00-\u9fff]")

CATEGORY_ORDER = ["preferred", "avoid", "terms", "connectors", "examples", "other"]
CATEGORY_LABELS = {
    "preferred": "常用表述",
    "avoid": "回避表述",
    "terms": "术语",
    "connectors": "连接与承接",
    "examples": "例句",
    "other": "其他",
}
CATEGORY_HINTS = [
    ("avoid", ("回避", "禁用", "避免", "不要用", "禁词", "避免词", "ai味", "ai 味", "ai腔", "avoid", "banned", "forbidden")),
    ("connectors", ("连接", "承接", "过渡", "connector", "transition")),
    ("terms", ("术语", "名词", "专名", "glossary", "term")),
    ("examples", ("例句", "示例", "范例", "example", "sample")),
    ("preferred", ("常用", "偏好", "喜欢", "惯用", "爱用", "preferred", "favorite", "favourite")),
]

TABLE_HEADER_WORDS = {
    "文本",
    "表述",
    "词条",
    "词语",
    "例句",
    "原句",
    "句子",
    "text",
    "phrase",
    "term",
    "example",
}
JSON_ITEM_KEYS = {
    "text",
    "phrase",
    "term",
    "value",
    "表述",
    "文本",
    "词语",
    "category",
    "type",
    "类别",
    "分类",
    "note",
    "说明",
    "desc",
    "reason",
    "理由",
    "备注",
}
JSON_META_KEYS = {"name", "title", "description", "version", "说明", "名称", "描述", "版本"}

GUIDE_TEXT = """# 个人素材库使用说明

本目录是使用者专属素材库，只保存在本地，不提交公共仓库。

- `corpus/`：放本人撰写的文稿，支持 TXT、Markdown、HTML、CSV、TSV、DOCX、PPTX、XLSX。
- `databases/`：放自备词库，支持 Markdown、TXT、JSON、CSV、TSV。可用“常用表述”“回避表述”“术语”“连接与承接”“例句”分类。
- `style-profile.md`、`voice-samples.md`、`corpus-index.json`：由同步命令生成，重新同步会更新自动统计。
- `expression-library.local.md`：由 `scripts/log_expression.py` 记录确认有效的改法。

常用命令（在技能目录运行）：

```sh
python scripts/personal_corpus.py sync
python scripts/personal_corpus.py status
python scripts/personal_corpus.py search "关键词"
python scripts/personal_corpus.py check 待查文稿.docx
```

模板见 `词库模板.md`，完整说明见技能的 `references/personal-corpus.md`。
"""


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass


def personal_home(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    env = os.environ.get("WRITTEN_RIGOR_HOME", "").strip()
    if env:
        return Path(env).expanduser().resolve()
    return DEFAULT_HOME.resolve()


def now_iso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def match_category(label: str) -> str:
    lower = (label or "").strip().lower()
    if not lower:
        return "preferred"
    for key, words in CATEGORY_HINTS:
        for word in words:
            if word in lower:
                return key
    return "other"


def clean_text(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def append_entry(
    entries: list[dict],
    seen: set[tuple[str, str]],
    category: str,
    text: object,
    note: object = "",
    source: str = "",
    group: str = "",
) -> None:
    value = clean_text(text)[:400].strip()
    if not value:
        return
    key = (category, value)
    if key in seen:
        return
    seen.add(key)
    entries.append(
        {
            "category": category,
            "text": value,
            "note": clean_text(note)[:400],
            "source": source,
            "group": clean_text(group)[:120],
        }
    )


def collect_files(
    default_dir: Path,
    extras: list[str] | None,
    suffixes: set[str],
    max_files: int,
    max_bytes: int,
) -> tuple[list[Path], list[str]]:
    files: list[Path] = []
    warnings: list[str] = []
    seen: set[Path] = set()

    def add_file(path: Path, explicit: bool = False) -> None:
        try:
            resolved = path.resolve()
        except OSError:
            return
        if resolved in seen:
            return
        seen.add(resolved)
        name = path.name
        if name.startswith(".") or name.startswith("~$") or name.lower() in SKIP_NAMES:
            return
        if path.suffix.lower() not in suffixes:
            if explicit:
                warnings.append(f"未支持的格式，已跳过：{path}")
            return
        try:
            size = path.stat().st_size
        except OSError as exc:
            warnings.append(f"无法读取文件信息，已跳过：{path}（{exc}）")
            return
        if size > max_bytes:
            warnings.append(f"文件超过 {max_bytes // (1024 * 1024)} MB，已跳过：{path}")
            return
        files.append(path)

    def walk(directory: Path) -> None:
        if not directory.exists():
            return
        for item in sorted(directory.rglob("*")):
            if not item.is_file():
                continue
            try:
                relative = item.relative_to(directory)
            except ValueError:
                relative = Path(item.name)
            if any(part.startswith(".") for part in relative.parts):
                continue
            add_file(item)

    walk(default_dir)
    for raw in extras or []:
        path = Path(raw).expanduser()
        if not path.exists():
            warnings.append(f"路径不存在：{raw}")
        elif path.is_dir():
            walk(path)
        elif path.is_file():
            add_file(path, explicit=True)
    if len(files) > max_files:
        warnings.append(f"文件数超过上限 {max_files}，只处理前 {max_files} 个。")
        files = files[:max_files]
    return files, warnings


def ensure_layout(home: Path) -> None:
    (home / "corpus").mkdir(parents=True, exist_ok=True)
    (home / "databases").mkdir(parents=True, exist_ok=True)
    guide = home / GUIDE_FILENAME
    if not guide.exists():
        guide.write_text(GUIDE_TEXT, encoding="utf-8")
    template_src = SKILL_ROOT / "templates" / "personal-database.md"
    template_dst = home / TEMPLATE_FILENAME
    if template_src.exists() and not template_dst.exists():
        template_dst.write_text(template_src.read_text(encoding="utf-8"), encoding="utf-8")


def extract_file_sentences(path: Path) -> tuple[int, list[dict]]:
    units = lint_text.extract_units(path)
    sentences: list[dict] = []
    for unit in units:
        text = (unit.text or "").strip()
        if not text or unit.kind == "label":
            continue
        for match in SENTENCE_RE.finditer(text):
            sentence = match.group(0).strip()
            if len(HAN_CHAR_RE.findall(sentence)) >= 6:
                sentences.append({"text": sentence, "location": unit.location})
    return len(units), sentences


def scan_corpus(files: list[Path]) -> tuple[list[dict], list[dict], list[str]]:
    records: list[dict] = []
    file_rows: list[dict] = []
    warnings: list[str] = []
    for index, path in enumerate(files):
        try:
            unit_count, sentences = extract_file_sentences(path)
            digest = sha256_file(path)
        except Exception as exc:  # 损坏或加密文件不能中断整次同步
            warnings.append(f"无法读取文稿：{path}（{exc}）")
            file_rows.append({"path": str(path), "name": path.name, "status": "error", "error": str(exc)})
            continue
        for item in sentences:
            records.append(
                {
                    "file_index": index,
                    "source": path.name,
                    "path": str(path),
                    "location": item["location"],
                    "text": item["text"],
                }
            )
        file_rows.append(
            {
                "path": str(path),
                "name": path.name,
                "status": "ok",
                "sha256": digest,
                "units": unit_count,
                "sentences": len(sentences),
                "chars": sum(len(HAN_CHAR_RE.findall(item["text"])) for item in sentences),
            }
        )
    return records, file_rows, warnings


def corpus_stats(records: list[dict], file_rows: list[dict]) -> dict:
    lengths = [len(HAN_CHAR_RE.findall(record["text"])) for record in records]
    return {
        "files": sum(1 for row in file_rows if row.get("status") == "ok"),
        "sentences": len(records),
        "chars": sum(lengths),
        "avg_sentence_chars": round(statistics.mean(lengths), 1) if lengths else 0.0,
        "median_sentence_chars": round(statistics.median(lengths), 1) if lengths else 0.0,
    }


def baseline_avoid_terms() -> list[str]:
    lexicon = lint_text.load_lexicon()
    terms: set[str] = set()
    terms.update(item for item in lexicon.get("hard_colloquial", []) if isinstance(item, str))
    terms.update(item for item in lexicon.get("vague_terms", []) if isinstance(item, str))
    terms.update(item for item in lexicon.get("telegraphic_known", []) if isinstance(item, str))
    for item in lexicon.get("known_anti_patterns", []):
        if isinstance(item, dict) and isinstance(item.get("pattern"), str):
            terms.add(item["pattern"])
    for item in lexicon.get("review_colloquial", []):
        if isinstance(item, dict) and isinstance(item.get("label"), str):
            terms.add(item["label"])
    return sorted(term for term in terms if term)


def extract_phrase_candidates(
    records: list[dict], baseline_terms: list[str], limit: int = 30
) -> list[dict]:
    counts: Counter[str] = Counter()
    docs: dict[str, set[int]] = defaultdict(set)
    for record in records:
        seen: set[str] = set()
        for run in HAN_RUN_RE.findall(record["text"]):
            if len(run) < 4:
                continue
            max_size = min(8, len(run))
            for size in range(4, max_size + 1):
                for index in range(len(run) - size + 1):
                    gram = run[index : index + size]
                    if gram in seen:
                        continue
                    meaningful = sum(1 for char in gram if char not in flow_check.STOP_CHARS)
                    if meaningful < max(2, size // 2):
                        continue
                    seen.add(gram)
        for gram in seen:
            counts[gram] += 1
            docs[gram].add(record["file_index"])
    items: list[dict] = []
    for gram, count in counts.items():
        if count < 2:
            continue
        if any(term in gram for term in baseline_terms):
            continue
        items.append({"text": gram, "count": count, "documents": len(docs[gram])})
    items.sort(key=lambda row: (-row["documents"], -row["count"], -len(row["text"]), row["text"]))
    selected: list[dict] = []
    for item in items:
        if any(item["text"] in kept["text"] for kept in selected):
            continue
        selected.append(item)
        if len(selected) >= limit:
            break
    return selected


def count_connectors(records: list[dict]) -> list[dict]:
    counts: Counter[tuple[str, str]] = Counter()
    for record in records:
        text = record["text"]
        for name, category, pattern in flow_check.CONNECTOR_PATTERNS:
            occurrences = len(pattern.findall(text))
            if occurrences:
                counts[(name, category)] += occurrences
    result = [
        {"name": name, "category": category, "count": count}
        for (name, category), count in counts.items()
    ]
    result.sort(key=lambda row: (-row["count"], row["name"]))
    return result


def count_terms_in_records(records: list[dict], terms: list[str]) -> list[dict]:
    hits: list[dict] = []
    for term in terms:
        if not term:
            continue
        count = sum(record["text"].count(term) for record in records)
        if count:
            hits.append({"text": term, "count": count})
    hits.sort(key=lambda row: (-row["count"], row["text"]))
    return hits


def select_samples(
    records: list[dict], phrases: list[dict], avoid_terms: list[str], limit: int = 24
) -> list[dict]:
    phrase_texts = [item["text"] for item in phrases[:12]]
    connector_names = [name for name, _, _ in flow_check.CONNECTORS if "……" not in name]
    seen_texts: set[str] = set()
    candidates: list[tuple[int, dict]] = []
    for record in records:
        text = record["text"]
        if not (12 <= len(text) <= 70):
            continue
        if any(term and term in text for term in avoid_terms):
            continue
        if text in seen_texts:
            continue
        seen_texts.add(text)
        score = 0
        if any(name in text for name in connector_names):
            score += 2
        if any(phrase in text for phrase in phrase_texts):
            score += 2
        if 18 <= len(text) <= 50:
            score += 1
        candidates.append((score, record))
    candidates.sort(key=lambda item: (-item[0], item[1]["text"]))
    selected: list[dict] = []
    per_file: Counter[int] = Counter()
    for _, record in candidates:
        if per_file[record["file_index"]] >= 4:
            continue
        selected.append(
            {
                "text": record["text"],
                "source": record["source"],
                "location": record["location"],
            }
        )
        per_file[record["file_index"]] += 1
        if len(selected) >= limit:
            break
    return selected


def as_items(value: object) -> list:
    if isinstance(value, list):
        return value
    if isinstance(value, dict) and not (JSON_ITEM_KEYS & {str(key) for key in value}):
        return [{"text": key, "note": item} for key, item in value.items()]
    return [value]


def parse_json_database(path: Path) -> tuple[list[dict], list[str]]:
    entries: list[dict] = []
    seen: set[tuple[str, str]] = set()
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return [], [f"词库 JSON 解析失败：{path.name}（{exc}）"]
    groups: list[tuple[str, object]] = []
    if isinstance(data, dict):
        for key, value in data.items():
            if str(key).lower() in JSON_META_KEYS:
                continue
            groups.append((str(key), value))
    elif isinstance(data, list):
        groups.append(("常用表述", data))
    else:
        return [], [f"词库 JSON 顶层应为对象或数组：{path.name}"]
    for raw_key, value in groups:
        group_key = match_category(raw_key)
        for item in as_items(value):
            category = group_key
            group = raw_key if group_key == "other" else ""
            text: object = ""
            note: object = ""
            if isinstance(item, str):
                text = item
            elif isinstance(item, dict):
                own = item.get("category") or item.get("type") or item.get("类别") or item.get("分类")
                if isinstance(own, str) and own.strip():
                    category = match_category(own)
                    group = own.strip() if category == "other" else ""
                text = (
                    item.get("text")
                    or item.get("phrase")
                    or item.get("term")
                    or item.get("value")
                    or item.get("表述")
                    or item.get("文本")
                    or item.get("词语")
                    or ""
                )
                note = (
                    item.get("note")
                    or item.get("说明")
                    or item.get("desc")
                    or item.get("reason")
                    or item.get("理由")
                    or item.get("备注")
                    or ""
                )
                if not note:
                    extras = [
                        f"{key}：{value}"
                        for key, value in item.items()
                        if key not in JSON_ITEM_KEYS and isinstance(value, (str, int, float))
                    ]
                    note = "；".join(extras)
            append_entry(entries, seen, category, text, note, path.name, group)
    return entries, []


def parse_csv_database(path: Path) -> tuple[list[dict], list[str]]:
    entries: list[dict] = []
    seen: set[tuple[str, str]] = set()
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as exc:
        return [], [f"词库读取失败：{path.name}（{exc}）"]
    delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
    rows = [row for row in csv.reader(io.StringIO(text), delimiter=delimiter) if any(cell.strip() for cell in row)]
    if not rows:
        return [], []

    def find_column(names: tuple[str, ...]) -> int | None:
        for index, cell in enumerate(rows[0]):
            header = cell.strip().lower()
            if any(name in header for name in names):
                return index
        return None

    type_col = find_column(("类别", "分类", "type", "category"))
    text_col = find_column(("文本", "表述", "词条", "词语", "原句", "句子", "text", "phrase", "term"))
    note_col = find_column(("说明", "备注", "理由", "note", "reason", "desc"))
    has_header = any(column is not None for column in (type_col, text_col, note_col))
    start = 1 if has_header else 0
    if text_col is None:
        text_col = 0
    for row in rows[start:]:
        label = row[type_col].strip() if type_col is not None and type_col < len(row) else ""
        category = match_category(label) if label else "preferred"
        text = row[text_col] if text_col < len(row) else ""
        note = row[note_col] if note_col is not None and note_col < len(row) else ""
        append_entry(entries, seen, category, text, note, path.name, label if category == "other" else "")
    return entries, []


def parse_text_database(path: Path) -> tuple[list[dict], list[str]]:
    entries: list[dict] = []
    seen: set[tuple[str, str]] = set()
    try:
        lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError as exc:
        return [], [f"词库读取失败：{path.name}（{exc}）"]
    category = "preferred"
    group = ""
    in_fence = False
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("<!--"):
            continue
        if line.startswith("```") or line.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        heading_match = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if heading_match or (line.startswith("【") and line.endswith("】")):
            level = len(heading_match.group(1)) if heading_match else 2
            heading = heading_match.group(2).strip() if heading_match else line.strip("【】 ")
            key = match_category(heading)
            if key != "other":
                category, group = key, ""
            elif level == 1:
                continue
            else:
                category, group = "other", heading
            continue
        if re.fullmatch(r"\|?[\s:\-|]+\|?", line) and "-" in line:
            continue
        if line.startswith("|") and line.count("|") >= 2:
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if cells and cells[0].lower() in TABLE_HEADER_WORDS:
                continue
            text = cells[0] if cells else ""
            note = cells[1] if len(cells) > 1 else ""
        else:
            cleaned = re.sub(r"^(?:[-*+]\s+|\d+[.、)）]\s*)", "", line)
            if "｜" in cleaned:
                text, note = cleaned.split("｜", 1)
            elif cleaned.count("|") == 1:
                text, note = cleaned.split("|", 1)
            else:
                text, note = cleaned, ""
        append_entry(entries, seen, category, text, note, path.name, group)
    return entries, []


def scan_databases(files: list[Path]) -> tuple[list[dict], list[dict], list[str]]:
    entries: list[dict] = []
    seen: set[tuple[str, str]] = set()
    rows: list[dict] = []
    warnings: list[str] = []
    for path in files:
        suffix = path.suffix.lower()
        if suffix == ".json":
            found, warns = parse_json_database(path)
        elif suffix in {".csv", ".tsv"}:
            found, warns = parse_csv_database(path)
        else:
            found, warns = parse_text_database(path)
        added = 0
        for entry in found:
            key = (entry["category"], entry["text"])
            if key in seen:
                continue
            seen.add(key)
            entries.append(entry)
            added += 1
        rows.append(
            {
                "path": str(path),
                "name": path.name,
                "status": "ok" if not warns else "warning",
                "entries": added,
                "warnings": warns,
            }
        )
        warnings.extend(warns)
    return entries, rows, warnings


def load_expression_library(home: Path) -> dict:
    path = home / log_expression.LIBRARY_FILENAME
    if not path.exists():
        return {"path": str(path), "count": 0, "categories": {}, "recent": []}
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        rows = log_expression.read_rows(text)
    except OSError:
        return {"path": str(path), "count": 0, "categories": {}, "recent": []}
    counts = Counter(row.get("类别", "") for row in rows)
    return {
        "path": str(path),
        "count": len(rows),
        "categories": dict(counts),
        "recent": rows[-10:],
    }


def format_entry(entry: dict) -> str:
    text = entry["text"]
    if entry.get("group"):
        text = f"[{entry['group']}] {text}"
    if entry.get("note"):
        text += f"｜{entry['note']}"
    if entry.get("source"):
        text += f"（来源：{entry['source']}）"
    return text


def render_profile(report: dict) -> str:
    stats = report["corpus_stats"]
    categories = report["categories"]
    lines: list[str] = ["# 个人文风档案", ""]
    lines.append(f"生成时间：{report['generated_at']}")
    lines.append(f"素材库位置：`{report['home']}`")
    lines.append("")
    lines.append(
        "本文件由 `scripts/personal_corpus.py sync` 生成。固定偏好写入 `databases/` 下的词库；重新同步会更新自动统计。"
    )
    lines += [
        "",
        "## 一、概况",
        "",
        f"- 本人文稿：{stats['files']} 篇，{stats['sentences']} 句；平均每句 {stats['avg_sentence_chars']} 字，中位数 {stats['median_sentence_chars']} 字。",
        (
            f"- 自备词库：{len(report['database_files'])} 份；常用表述 {len(categories['preferred'])} 条，"
            f"回避表述 {len(categories['avoid'])} 条，术语 {len(categories['terms'])} 条，"
            f"连接与承接 {len(categories['connectors'])} 条，例句 {len(categories['examples'])} 条，"
            f"其他 {len(categories['other'])} 条。"
        ),
        f"- 已确认改法：{report['expression_library']['count']} 条。",
    ]
    if report.get("corpus_warning"):
        lines.append(f"- 提醒：{report['corpus_warning']}")

    lines += ["", "## 二、自备词库"]
    for key in CATEGORY_ORDER:
        if key == "other" and not categories[key]:
            continue
        lines += ["", f"### {CATEGORY_LABELS[key]}", ""]
        if categories[key]:
            lines.extend(f"- {format_entry(entry)}" for entry in categories[key])
        else:
            lines.append("（未提供）")

    lines += ["", "## 三、旧稿高频表达（自动提取，仅作候选）", ""]
    if report["top_phrases"]:
        for phrase in report["top_phrases"]:
            lines.append(
                f"- 「{phrase['text']}」：出现 {phrase['count']} 次，见于 {phrase['documents']} 篇"
            )
        lines += [
            "",
            "说明：跨两篇以上文稿出现，或经使用者确认后，才作为稳定偏好；只在单句出现一次的词不列入。",
        ]
    else:
        lines.append("（暂无。同一表达出现两次以上才会列入。）")

    lines += ["", "## 四、连接与承接习惯", ""]
    if report["connectors"]:
        for connector in report["connectors"][:20]:
            lines.append(f"- {connector['name']}（{connector['category']}）：{connector['count']} 次")
    else:
        lines.append("（暂无）")

    lines += ["", "## 五、旧稿中仍出现的回避表述", ""]
    if not categories["avoid"]:
        lines.append("（未设置回避表述）")
    elif report["avoid_hits"]:
        for hit in report["avoid_hits"]:
            lines.append(f"- 「{hit['text']}」：{hit['count']} 次")
        lines += ["", "旧稿中的出现说明这是历史习惯；本轮写作和去 AI 味检查应换用准确表达。"]
    else:
        lines.append("（未出现已列出的回避表述）")

    lines += ["", "## 六、本人句例", ""]
    if report["samples"]:
        lines.append(
            f"共 {len(report['samples'])} 句，见 `voice-samples.md`。只用于体会使用者原有的句长、连接和措辞，"
            "不把句中的人名、金额、案情和结论带入新文稿。"
        )
    else:
        lines.append("（暂无可用句例）")

    lines += ["", "## 七、已确认的有效改法", ""]
    recent = report["expression_library"]["recent"]
    if recent:
        for row in recent:
            lines.append(
                f"- {row.get('原句', '')} → {row.get('改句', '')}（{row.get('类别', '')}）"
            )
    else:
        lines.append("（暂无）")

    lines += [
        "",
        "## 八、使用边界",
        "",
        "- 个人词库中的回避表述用于本轮去 AI 味检查；旧稿中的历史习惯不要照搬。",
        "- 个人常用表述和术语在本轮优先使用；与事实、法律条件、原件和审批要求冲突时，以事实和法律为准。",
        "- 旧稿句例只用于体会句长、连接和措辞，不把其中的人名、金额、案情和结论带入新文稿。",
        "- 素材不足时，文风判断只供参考，不声称已经掌握作者风格。",
        "",
    ]
    return "\n".join(lines)


def render_samples(report: dict) -> str:
    samples = report["samples"]
    lines = [
        "# 本人文稿句例",
        "",
        "以下句子选自本人文稿，只用于本地体会句长、连接和措辞。不把其中的人名、金额、案情和结论带入新文稿。",
        "",
    ]
    if samples:
        lines.append(f"共 {len(samples)} 句。")
        lines.append("")
        for index, sample in enumerate(samples, 1):
            lines.append(
                f"{index}. 「{sample['text']}」（`{sample['source']}`，{sample['location']}）"
            )
    else:
        lines.append("（暂无可用句例）")
    lines.append("")
    return "\n".join(lines)


def run_init(home: Path) -> int:
    ensure_layout(home)
    print(f"个人素材库已就绪：{home}")
    print(f"- 文稿目录：{home / 'corpus'}")
    print(f"- 词库目录：{home / 'databases'}")
    print(f"- 使用说明：{home / GUIDE_FILENAME}")
    print(f"- 词库模板：{home / TEMPLATE_FILENAME}")
    return 0


def run_sync(
    home: Path,
    corpus_extras: list[str] | None,
    database_extras: list[str] | None,
    max_files: int,
    max_bytes: int,
) -> dict:
    ensure_layout(home)
    corpus_files, corpus_warnings = collect_files(
        home / "corpus", corpus_extras, CORPUS_SUFFIXES, max_files, max_bytes
    )
    database_files, database_warnings = collect_files(
        home / "databases", database_extras, DATABASE_SUFFIXES, max_files, max_bytes
    )
    records, file_rows, scan_warnings = scan_corpus(corpus_files)
    entries, database_rows, database_warnings_2 = scan_databases(database_files)

    categories: dict[str, list[dict]] = {key: [] for key in CATEGORY_ORDER}
    for entry in entries:
        categories[entry["category"]].append(entry)
    avoid_terms = [entry["text"] for entry in categories["avoid"]]
    preferred_terms = [entry["text"] for entry in categories["preferred"]]

    stats = corpus_stats(records, file_rows)
    if stats["files"] == 0:
        corpus_warning = "暂无本人文稿；不要凭空推断作者文风。"
    elif stats["files"] < 5 or stats["sentences"] < 30:
        corpus_warning = "本人文稿较少（少于 5 篇或少于 30 句），文风判断仅供参考。"
    else:
        corpus_warning = ""

    phrases = extract_phrase_candidates(records, baseline_avoid_terms())
    report = {
        "version": VERSION,
        "generated_at": now_iso(),
        "home": str(home),
        "corpus_stats": stats,
        "corpus_warning": corpus_warning,
        "corpus_files": file_rows,
        "database_files": database_rows,
        "categories": categories,
        "category_counts": {key: len(categories[key]) for key in CATEGORY_ORDER},
        "top_phrases": phrases,
        "connectors": count_connectors(records),
        "avoid_hits": count_terms_in_records(records, avoid_terms),
        "preferred_hits": count_terms_in_records(records, preferred_terms),
        "samples": select_samples(records, phrases, avoid_terms),
        "expression_library": load_expression_library(home),
        "warnings": corpus_warnings + database_warnings + scan_warnings + database_warnings_2,
    }
    (home / PROFILE_FILENAME).write_text(render_profile(report), encoding="utf-8")
    (home / SAMPLES_FILENAME).write_text(render_samples(report), encoding="utf-8")
    (home / INDEX_FILENAME).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def print_sync_summary(report: dict) -> None:
    stats = report["corpus_stats"]
    counts = report["category_counts"]
    print(f"已同步个人素材库：{report['home']}")
    print(
        f"- 文稿：{stats['files']} 篇，{stats['sentences']} 句；文风档案、句例和索引已写入。"
    )
    print(
        f"- 词库：{len(report['database_files'])} 份；常用 {counts['preferred']} 条，回避 {counts['avoid']} 条，"
        f"术语 {counts['terms']} 条，连接 {counts['connectors']} 条，例句 {counts['examples']} 条。"
    )
    print(f"- 已确认改法：{report['expression_library']['count']} 条。")
    if report.get("corpus_warning"):
        print(f"- 提醒：{report['corpus_warning']}")
    for warning in report.get("warnings", [])[:20]:
        print(f"- 注意：{warning}")
    if len(report.get("warnings", [])) > 20:
        print(f"- 另有 {len(report['warnings']) - 20} 条提醒，详见 corpus-index.json。")


def count_supported(directory: Path, suffixes: set[str]) -> int:
    if not directory.exists():
        return 0
    total = 0
    for path in directory.rglob("*"):
        if not path.is_file():
            continue
        name = path.name
        if name.startswith(".") or name.startswith("~$") or name.lower() in SKIP_NAMES:
            continue
        if path.suffix.lower() in suffixes:
            total += 1
    return total


def status_payload(home: Path) -> dict:
    index_path = home / INDEX_FILENAME
    index: dict = {}
    if index_path.exists():
        try:
            index = json.loads(index_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            index = {}
    return {
        "version": VERSION,
        "home": str(home),
        "exists": home.exists(),
        "corpus_files": count_supported(home / "corpus", CORPUS_SUFFIXES),
        "database_files": count_supported(home / "databases", DATABASE_SUFFIXES),
        "profile": (home / PROFILE_FILENAME).exists(),
        "voice_samples": (home / SAMPLES_FILENAME).exists(),
        "index": index_path.exists(),
        "generated_at": index.get("generated_at"),
        "corpus_stats": index.get("corpus_stats"),
        "samples": len(index.get("samples", [])),
        "expression_library_count": (
            index.get("expression_library", {}).get("count", 0) if index else 0
        ),
    }


def print_status(payload: dict) -> None:
    print(f"个人素材库：{payload['home']}")
    if not payload["exists"]:
        print("状态：尚未建立。运行 python scripts/personal_corpus.py init 建立目录。")
        return
    print(f"- 文稿文件：{payload['corpus_files']} 篇")
    print(f"- 词库文件：{payload['database_files']} 份")
    if payload["profile"]:
        print(f"- 文风档案：已生成（{payload.get('generated_at') or '时间未知'}）")
    else:
        print("- 文风档案：尚未生成，运行 python scripts/personal_corpus.py sync")
    print(f"- 本人句例：{payload['samples']} 句")
    print(f"- 已确认改法：{payload['expression_library_count']} 条")
    stats = payload.get("corpus_stats") or {}
    if stats:
        print(f"- 上次统计：{stats.get('files', 0)} 篇，{stats.get('sentences', 0)} 句")


def run_search(home: Path, query: str, limit: int) -> dict:
    matches: list[dict] = []
    needle = query.casefold()
    corpus_files, _ = collect_files(
        home / "corpus", [], CORPUS_SUFFIXES, MAX_FILES, int(MAX_FILE_MB * 1024 * 1024)
    )
    for path in corpus_files:
        if len(matches) >= limit:
            break
        try:
            _, sentences = extract_file_sentences(path)
        except Exception:
            continue
        for sentence in sentences:
            if needle in sentence["text"].casefold():
                matches.append(
                    {
                        "type": "文稿",
                        "text": sentence["text"],
                        "source": path.name,
                        "location": sentence["location"],
                    }
                )
                if len(matches) >= limit:
                    break
    if len(matches) < limit:
        database_files, _ = collect_files(
            home / "databases", [], DATABASE_SUFFIXES, MAX_FILES, int(MAX_FILE_MB * 1024 * 1024)
        )
        entries, _, _ = scan_databases(database_files)
        for entry in entries:
            haystack = f"{entry['text']} {entry['note']} {entry['group']}".casefold()
            if needle in haystack:
                matches.append(
                    {
                        "type": f"词库·{CATEGORY_LABELS.get(entry['category'], entry['category'])}",
                        "text": entry["text"],
                        "note": entry["note"],
                        "source": entry["source"],
                        "location": "",
                    }
                )
                if len(matches) >= limit:
                    break
    if len(matches) < limit:
        library_path = home / log_expression.LIBRARY_FILENAME
        if library_path.exists():
            rows = log_expression.read_rows(
                library_path.read_text(encoding="utf-8-sig", errors="replace")
            )
            for row in rows:
                haystack = f"{row.get('原句', '')} {row.get('改句', '')}".casefold()
                if needle in haystack:
                    matches.append(
                        {
                            "type": "已确认改法",
                            "text": row.get("改句", ""),
                            "note": row.get("原句", ""),
                            "source": library_path.name,
                            "location": row.get("日期", ""),
                        }
                    )
                    if len(matches) >= limit:
                        break
    return {
        "version": VERSION,
        "home": str(home),
        "query": query,
        "limit": limit,
        "matches": matches,
    }


def print_search(payload: dict) -> None:
    matches = payload["matches"]
    print(f"个人素材库检索：{payload['query']}（命中 {len(matches)} 条）")
    if not matches:
        print("未找到匹配内容。可以先把文稿放入 personal/corpus/，把词库放入 personal/databases/，再运行 sync。")
        return
    for match in matches:
        if match["type"] == "文稿":
            print(f"- [文稿] {match['text']}（{match['source']}，{match['location']}）")
        elif match["type"] == "已确认改法":
            print(f"- [已确认改法] {match.get('note', '')} → {match['text']}（{match['source']}）")
        else:
            note = f"｜{match['note']}" if match.get("note") else ""
            source = f"（来源：{match['source']}）" if match.get("source") else ""
            print(f"- [{match['type']}] {match['text']}{note}{source}")


def run_check(home: Path, paths: list[str], never_fail: bool) -> tuple[int, dict]:
    database_files, _ = collect_files(
        home / "databases", [], DATABASE_SUFFIXES, MAX_FILES, int(MAX_FILE_MB * 1024 * 1024)
    )
    entries, _, _ = scan_databases(database_files)
    avoid_entries = [entry for entry in entries if entry["category"] == "avoid"]
    preferred_entries = [entry for entry in entries if entry["category"] == "preferred"]
    hits: list[dict] = []
    preferred_counts: Counter[str] = Counter()
    file_results: list[dict] = []
    for raw in paths:
        path = Path(raw)
        if not path.exists():
            print(f"找不到文件：{raw}", file=sys.stderr)
            return 2, {}
        try:
            units = lint_text.extract_units(path)
        except Exception as exc:
            print(f"无法读取：{raw}（{exc}）", file=sys.stderr)
            return 2, {}
        file_hits = 0
        for unit in units:
            text = unit.text or ""
            for entry in avoid_entries:
                term = entry["text"]
                occurrences = text.count(term)
                if not occurrences:
                    continue
                start = text.find(term)
                excerpt = lint_text.make_excerpt(text, start, start + len(term))
                for _ in range(occurrences):
                    hits.append(
                        {
                            "term": term,
                            "source": path.name,
                            "location": unit.location,
                            "excerpt": excerpt,
                        }
                    )
                file_hits += occurrences
            for entry in preferred_entries:
                preferred_counts[entry["text"]] += text.count(entry["text"])
        file_results.append({"file": str(path), "hits": file_hits})
    report = {
        "version": VERSION,
        "home": str(home),
        "files": file_results,
        "avoid_terms": len(avoid_entries),
        "avoid_hits": hits,
        "preferred_usage": [
            {"text": text, "count": count}
            for text, count in preferred_counts.most_common()
            if count
        ],
        "summary": {"hits": len(hits), "files": len(file_results), "avoid_terms": len(avoid_entries)},
    }
    if not avoid_entries:
        report["note"] = "个人素材库未设置回避表述，本次未做个人回避词检查。"
    return (1 if hits and not never_fail else 0), report


def print_check(report: dict) -> None:
    print(f"个人回避表述检查（{report['home']}）")
    summary = report["summary"]
    print(
        f"- 检查文件 {summary['files']} 个，回避表述 {summary['avoid_terms']} 条，命中 {summary['hits']} 处。"
    )
    if report.get("note"):
        print(f"- 说明：{report['note']}")
    for hit in report["avoid_hits"][:50]:
        print(f"- 「{hit['term']}」{hit['source']}，{hit['location']}：{hit['excerpt']}")
    if len(report["avoid_hits"]) > 50:
        print(f"- 另有 {len(report['avoid_hits']) - 50} 处，详见 --json 输出。")
    if report["preferred_usage"]:
        used = "、".join(f"{item['text']}×{item['count']}" for item in report["preferred_usage"][:10])
        print(f"- 个人常用表述使用情况：{used}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="个人素材库：读取本人文稿和词库，生成本地文风档案，并按个人回避表述检查文稿。"
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    def add_home(sub: argparse.ArgumentParser) -> None:
        sub.add_argument(
            "--home",
            help="素材库目录；默认技能目录下的 personal/，也可用环境变量 WRITTEN_RIGOR_HOME 指定。",
        )

    init_parser = subparsers.add_parser("init", help="建立个人素材库目录、使用说明和词库模板。")
    add_home(init_parser)

    sync_parser = subparsers.add_parser("sync", help="扫描文稿和词库，生成文风档案、句例和索引。")
    add_home(sync_parser)
    sync_parser.add_argument("--corpus", action="append", default=[], help="额外文稿文件或目录，可重复指定。")
    sync_parser.add_argument("--database", action="append", default=[], help="额外词库文件或目录，可重复指定。")
    sync_parser.add_argument("--max-files", type=int, default=MAX_FILES, help="文稿和词库各最多处理的文件数。")
    sync_parser.add_argument("--max-file-mb", type=float, default=MAX_FILE_MB, help="单个文件大小上限，单位 MB。")
    sync_parser.add_argument("--json", action="store_true", help="输出 JSON。")

    status_parser = subparsers.add_parser("status", help="查看个人素材库状态。")
    add_home(status_parser)
    status_parser.add_argument("--json", action="store_true", help="输出 JSON。")

    search_parser = subparsers.add_parser("search", help="在本人文稿、词库和已确认改法中检索。")
    add_home(search_parser)
    search_parser.add_argument("query", nargs="+", help="检索词。")
    search_parser.add_argument("--limit", type=int, default=20, help="最多返回条数，默认 20。")
    search_parser.add_argument("--json", action="store_true", help="输出 JSON。")

    check_parser = subparsers.add_parser("check", help="用个人词库中的回避表述检查文稿。")
    add_home(check_parser)
    check_parser.add_argument("paths", nargs="+", help="待检查文稿。")
    check_parser.add_argument("--json", action="store_true", help="输出 JSON。")
    check_parser.add_argument("--never-fail", action="store_true", help="即使命中也不以退出码 1 结束。")
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    args = build_parser().parse_args(argv)
    home = personal_home(getattr(args, "home", None))
    if args.command == "init":
        return run_init(home)
    if args.command == "sync":
        report = run_sync(
            home,
            args.corpus,
            args.database,
            max(1, args.max_files),
            max(1, int(args.max_file_mb * 1024 * 1024)),
        )
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print_sync_summary(report)
        return 0
    if args.command == "status":
        payload = status_payload(home)
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print_status(payload)
        return 0
    if args.command == "search":
        payload = run_search(home, " ".join(args.query), max(1, args.limit))
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print_search(payload)
        return 0
    if args.command == "check":
        code, report = run_check(home, args.paths, args.never_fail)
        if code == 2:
            return code
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print_check(report)
        return code
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
