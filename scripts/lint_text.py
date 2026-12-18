#!/usr/bin/env python3
"""written-rigor-zh 交付前文本扫描器。

只使用 Python 标准库。对本地文本和 Office Open XML 文件做确定性初筛，
不联网、不上传内容，也不替代人工搭配检验与冷读。
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
import sys
import tempfile
from typing import Iterable
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile


VERSION = "1.11.0"
ROOT = Path(__file__).resolve().parent.parent
LEXICON_PATH = ROOT / "references" / "lexicon.json"
TESTS_PATH = ROOT / "tests" / "lint_cases.json"

SUPPORTED_SUFFIXES = {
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

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}
SEVERITY_ORDER = {"review": 1, "warn": 2, "error": 3}
LEVELS = {"review": "人工确认", "warn": "建议修改", "error": "必须修改"}
HEADER_TAGS = {"th", "button", "label", "option"}


BLOCK_TAGS = {
    *HEADER_TAGS,
    "title",
    "address",
    "article",
    "aside",
    "blockquote",
    "br",
    "dd",
    "div",
    "dl",
    "dt",
    "figcaption",
    "figure",
    "footer",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "header",
    "hr",
    "li",
    "main",
    "nav",
    "ol",
    "p",
    "section",
    "table",
    "td",
    "th",
    "tr",
    "ul",
}

SKIP_HTML_TAGS = {"code", "pre", "script", "style", "noscript", "template"}

URL_RE = re.compile(r"https?://[^\s<>\"'）)]+", re.IGNORECASE)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
SENTENCE_PUNCT_RE = re.compile(r"[。！？；]")
TABLE_SEPARATOR_RE = re.compile(r"^[\s|:\-]+$")


@dataclass(frozen=True)
class TextUnit:
    source: str
    location: str
    text: str
    kind: str = "text"


@dataclass
class Finding:
    source: str
    location: str
    rule: str
    severity: str
    message: str
    suggestion: str
    excerpt: str
    pattern_id: str = ""
    track: str = ""
    column: int = 1

    def as_dict(self) -> dict:
        return asdict(self)


def load_lexicon(path: Path = LEXICON_PATH) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        lexicon = json.load(handle)
    def read(name):
        return json.loads((ROOT / "references" / name).read_text(encoding="utf-8-sig"))
    patterns = read("patterns.json")
    labels = read("labels.json")
    lexicon["checks"] = [(p, re.compile(p["pattern"])) for p in patterns]
    lexicon["approved"] = set(labels["approved"]) | set(lexicon["stable_collocations"])
    lexicon["replace"] = labels["replace"]
    lexicon["label_mode"] = "headers"
    return lexicon


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def classify_kind(text: str) -> str:
    stripped = text.strip()
    if re.search(r"^(?:请|如需|倘若|未经|根据|由于|为了|为确保|本次|双方应|应当|不得|我们|总体来看)|[，。！？；]", stripped):
        return "text"
    if len(stripped) <= 24 and not SENTENCE_PUNCT_RE.search(stripped):
        return "label"
    return "text"


def clean_label(text: str) -> str:
    value = text.strip()
    value = re.sub(r"^#{1,6}\s*", "", value)
    value = re.sub(r"^[-*+]\s+", "", value)
    value = re.sub(r"^\d+[.、)]\s*", "", value)
    value = re.sub(r"^[（(]\d+[）)]\s*", "", value)
    return value.strip(" \t\r\n“”\"'‘’：:；;。.!！?？、,，")


def mask_ignored(text: str) -> str:
    chars = list(text)

    for pattern in (URL_RE, INLINE_CODE_RE):
        for match in pattern.finditer(text):
            for index in range(match.start(), match.end()):
                chars[index] = " "
    return "".join(chars)


def make_excerpt(text: str, start: int, end: int, limit: int = 120) -> str:
    if len(text) <= limit:
        return text
    half = max(12, (limit - (end - start)) // 2)
    left = max(0, start - half)
    right = min(len(text), end + half)
    prefix = "…" if left > 0 else ""
    suffix = "…" if right < len(text) else ""
    return prefix + text[left:right] + suffix


def overlaps(start: int, end: int, spans: list[tuple[int, int]]) -> bool:
    return any(start < span_end and end > span_start for span_start, span_end in spans)


def extract_plain_text(path: Path) -> list[TextUnit]:
    units: list[TextUnit] = []
    source = str(path)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    for line_number, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("|") and line.count("|") >= 2:
            cells = line.strip("|").split("|")
            for cell_number, cell in enumerate(cells, 1):
                cell = cell.strip()
                if cell:
                    units.append(
                        TextUnit(
                            source,
                            f"第 {line_number} 行第 {cell_number} 列",
                            cell,
                            classify_kind(cell),
                        )
                    )
        else:
            units.append(
                TextUnit(source, f"第 {line_number} 行", line, classify_kind(line))
            )
    return units


def extract_markdown(path: Path) -> list[TextUnit]:
    units: list[TextUnit] = []
    source = str(path)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    in_fence = False
    fence_marker = ""
    for line_number, raw_line in enumerate(text.splitlines(), 1):
        stripped = raw_line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            marker = stripped[:3]
            if not in_fence:
                in_fence = True
                fence_marker = marker
            elif marker == fence_marker:
                in_fence = False
            continue
        if in_fence or not stripped:
            continue

        if stripped.startswith("|") and stripped.count("|") >= 2:
            if TABLE_SEPARATOR_RE.fullmatch(stripped):
                continue
            for cell_number, cell in enumerate(stripped.strip("|").split("|"), 1):
                cell = cell.strip()
                if cell and not TABLE_SEPARATOR_RE.fullmatch(cell):
                    units.append(
                        TextUnit(
                            source,
                            f"第 {line_number} 行第 {cell_number} 列",
                            cell,
                            classify_kind(cell),
                        )
                    )
            continue

        cleaned = re.sub(r"^#{1,6}\s*", "", stripped)
        cleaned = re.sub(r"^[-*+]\s+", "", cleaned)
        cleaned = re.sub(r"^\d+[.、)]\s*", "", cleaned)
        if cleaned:
            units.append(
                TextUnit(
                    source,
                    f"第 {line_number} 行",
                    cleaned,
                    classify_kind(cleaned),
                )
            )
    return units


class VisibleHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.units: list[tuple[int, str, str]] = []
        self._header = False
        self._skip_depth = 0
        self._buffer: list[str] = []
        self._buffer_line = 1
        self._last_line = 1

    def _flush(self) -> None:
        value = "".join(self._buffer)
        self._buffer.clear()
        for line in value.splitlines():
            line = line.strip()
            if line:
                self.units.append((self._buffer_line, line, "header" if self._header else classify_kind(line)))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        self._last_line = self.getpos()[0]
        if tag in SKIP_HTML_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth == 0 and tag in BLOCK_TAGS:
            self._flush()
            self._buffer_line = self.getpos()[0]
            self._header = tag in HEADER_TAGS
        if not self._skip_depth:
            for key, value in attrs:
                if not value or not value.strip():
                    continue
                if key in {"alt", "title", "aria-label", "placeholder"} or (
                    key == "content" and tag == "meta" and dict(attrs).get("name") == "description"
                ) or (key == "value" and tag == "input" and dict(attrs).get("type") in {"button","submit","reset"}):
                    kind = "header" if key in {"aria-label", "value"} else classify_kind(value)
                    self.units.append((self.getpos()[0], value, kind))

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in SKIP_HTML_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if self._skip_depth == 0 and tag in BLOCK_TAGS:
            self._flush()
            if tag in HEADER_TAGS:
                self._header = False

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if not self._buffer:
            self._buffer_line = self.getpos()[0]
        self._buffer.append(data)

    def close(self) -> None:
        self._flush()
        super().close()


def extract_html(path: Path) -> list[TextUnit]:
    parser = VisibleHTMLParser()
    parser.feed(path.read_text(encoding="utf-8-sig", errors="replace"))
    parser.close()
    return [
        TextUnit(
            str(path),
            f"第 {line} 行",
            text,
            kind,
        )
        for line, text, kind in parser.units
    ]


def extract_csv(path: Path) -> list[TextUnit]:
    delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
    units: list[TextUnit] = []
    source = str(path)
    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as handle:
        reader = csv.reader(handle, delimiter=delimiter)
        for row_number, row in enumerate(reader, 1):
            for column_number, value in enumerate(row, 1):
                value = value.strip()
                if value:
                    units.append(
                        TextUnit(
                            source,
                            f"第 {row_number} 行第 {column_number} 列",
                            value,
                            "header" if row_number == 1 else classify_kind(value),
                        )
                    )
    return units


def _extract_xml_paragraphs(
    archive: ZipFile, part_names: Iterable[str], source: str
) -> list[TextUnit]:
    units: list[TextUnit] = []
    for name in sorted(part_names):
        try:
            root = ET.fromstring(archive.read(name))
        except (KeyError, ET.ParseError):
            continue
        header_paragraphs = set()
        for table in root.iter():
            if local_name(table.tag) != "tbl":
                continue
            first = next((e for e in table if local_name(e.tag) == "tr"), None)
            if first is not None:
                header_paragraphs.update(p for p in first.iter() if local_name(p.tag) == "p")
        paragraph_number = 0
        for element in root.iter():
            if local_name(element.tag) != "p":
                continue
            pieces = [
                node.text or ""
                for node in element.iter()
                if local_name(node.tag) == "t"
            ]
            text = "".join(pieces).strip()
            if not text:
                continue
            paragraph_number += 1
            units.append(
                TextUnit(
                    source,
                    f"{name} 第 {paragraph_number} 段",
                    text,
                    "header" if element in header_paragraphs else classify_kind(text),
                )
            )
    return units


def _extract_core_properties(
    archive: ZipFile, source: str, keys: tuple[str, ...]
) -> list[TextUnit]:
    name = "docProps/core.xml"
    if name not in archive.namelist():
        return []
    try:
        root = ET.fromstring(archive.read(name))
    except ET.ParseError:
        return []
    units: list[TextUnit] = []
    for element in root.iter():
        key = local_name(element.tag)
        if key not in keys:
            continue
        text = "".join(element.itertext()).strip()
        if text:
            units.append(
                TextUnit(source, f"文档属性/{key}", text, classify_kind(text))
            )
    return units


def _extract_alt_text(
    archive: ZipFile, part_names: Iterable[str], source: str
) -> list[TextUnit]:
    units: list[TextUnit] = []
    for name in sorted(part_names):
        try:
            root = ET.fromstring(archive.read(name))
        except (KeyError, ET.ParseError):
            continue
        for element in root.iter():
            if local_name(element.tag) not in {"docPr", "cNvPr"}:
                continue
            for attribute in ("descr", "title"):
                value = (element.attrib.get(attribute) or "").strip()
                if value:
                    units.append(
                        TextUnit(
                            source,
                            f"{name} 替代文本/{attribute}",
                            value,
                            classify_kind(value),
                        )
                    )
    return units


def extract_docx(path: Path) -> list[TextUnit]:
    source = str(path)
    with ZipFile(path) as archive:
        names = archive.namelist()
        parts = [
            name
            for name in names
            if name == "word/document.xml"
            or re.fullmatch(r"word/header\d*\.xml", name)
            or re.fullmatch(r"word/footer\d*\.xml", name)
            or name in {"word/footnotes.xml", "word/endnotes.xml", "word/comments.xml"}
        ]
        units = _extract_xml_paragraphs(archive, parts, source)
        units.extend(_extract_alt_text(archive, parts, source))
        units.extend(
            _extract_core_properties(archive, source, ("title", "subject", "description"))
        )
    return units


def extract_pptx(path: Path) -> list[TextUnit]:
    source = str(path)
    with ZipFile(path) as archive:
        names = archive.namelist()
        parts = [
            name
            for name in names
            if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)
            or re.fullmatch(r"ppt/notesSlides/notesSlide\d+\.xml", name)
            or re.fullmatch(r"ppt/comments/comment\d+\.xml", name)
            or re.fullmatch(r"ppt/slideLayouts/slideLayout\d+\.xml", name)
            or re.fullmatch(r"ppt/slideMasters/slideMaster\d+\.xml", name)
        ]
        units = _extract_xml_paragraphs(archive, parts, source)
        units.extend(_extract_alt_text(archive, parts, source))
        units.extend(
            _extract_core_properties(archive, source, ("title", "subject", "description"))
        )
    return units


def _shared_strings(archive: ZipFile) -> list[str]:
    name = "xl/sharedStrings.xml"
    if name not in archive.namelist():
        return []
    try:
        root = ET.fromstring(archive.read(name))
    except ET.ParseError:
        return []
    values: list[str] = []
    for item in root.iter():
        if local_name(item.tag) != "si":
            continue
        values.append(
            "".join(
                node.text or ""
                for node in item.iter()
                if local_name(node.tag) == "t"
            )
        )
    return values


def _sheet_name_map(archive: ZipFile) -> dict[str, str]:
    if "xl/workbook.xml" not in archive.namelist():
        return {}
    try:
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    except (KeyError, ET.ParseError):
        return {}
    rel_targets: dict[str, str] = {}
    for rel in rels.iter():
        if local_name(rel.tag) != "Relationship":
            continue
        rel_id = rel.attrib.get("Id")
        target = rel.attrib.get("Target")
        if rel_id and target:
            normalized = target.lstrip("/")
            if not normalized.startswith("xl/"):
                normalized = "xl/" + normalized
            rel_targets[rel_id] = normalized
    mapping: dict[str, str] = {}
    for sheet in workbook.iter():
        if local_name(sheet.tag) != "sheet":
            continue
        name = sheet.attrib.get("name", "")
        rel_id = ""
        for key, value in sheet.attrib.items():
            if local_name(key) == "id":
                rel_id = value
                break
        if rel_id in rel_targets:
            mapping[rel_targets[rel_id]] = name
    return mapping


def extract_xlsx(path: Path) -> list[TextUnit]:
    source = str(path)
    units: list[TextUnit] = []
    with ZipFile(path) as archive:
        names = archive.namelist()
        shared = _shared_strings(archive)
        names_map = _sheet_name_map(archive)
        sheet_parts = [
            name for name in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", name)
        ]
        for part in sorted(sheet_parts):
            try:
                root = ET.fromstring(archive.read(part))
            except ET.ParseError:
                continue
            sheet_label = names_map.get(part, part.rsplit("/", 1)[-1].replace(".xml", ""))
            for element in root.iter():
                if local_name(element.tag) not in {
                    "oddHeader",
                    "oddFooter",
                    "evenHeader",
                    "evenFooter",
                    "firstHeader",
                    "firstFooter",
                }:
                    continue
                value = "".join(element.itertext()).strip()
                if value:
                    units.append(
                        TextUnit(
                            source,
                            f"工作表“{sheet_label}”!页眉页脚/{local_name(element.tag)}",
                            value,
                            classify_kind(value),
                        )
                    )
            for cell in root.iter():
                if local_name(cell.tag) != "c":
                    continue
                cell_ref = cell.attrib.get("r", "")
                cell_type = cell.attrib.get("t", "")
                value = ""
                if cell_type == "inlineStr":
                    value = "".join(
                        node.text or ""
                        for node in cell.iter()
                        if local_name(node.tag) == "t"
                    )
                else:
                    raw_value = ""
                    for node in cell.iter():
                        if local_name(node.tag) == "v":
                            raw_value = node.text or ""
                            break
                    if cell_type == "s" and raw_value.isdigit():
                        index = int(raw_value)
                        if 0 <= index < len(shared):
                            value = shared[index]
                    else:
                        value = raw_value
                value = value.strip()
                if value:
                    units.append(
                        TextUnit(
                            source,
                            f"工作表“{sheet_label}”!{cell_ref}",
                            value,
                            "header" if re.fullmatch(r"[A-Z]+1", cell_ref) else classify_kind(value),
                        )
                    )

        for part in sorted(
            name for name in names if re.fullmatch(r"xl/(?:comments|comments/comment)\d*\.xml", name)
        ):
            try:
                root = ET.fromstring(archive.read(part))
            except ET.ParseError:
                continue
            for comment in root.iter():
                if local_name(comment.tag) != "comment":
                    continue
                ref = comment.attrib.get("ref", "")
                text = "".join(
                    node.text or ""
                    for node in comment.iter()
                    if local_name(node.tag) == "t"
                ).strip()
                if text:
                    units.append(
                        TextUnit(
                            source,
                            f"{part} 批注 {ref}",
                            text,
                            classify_kind(text),
                        )
                    )
        units.extend(
            _extract_core_properties(archive, source, ("title", "subject", "description"))
        )
        units.extend(
            _extract_alt_text(
                archive,
                (name for name in names if re.fullmatch(r"xl/drawings/drawing\d+\.xml", name)),
                source,
            )
        )
    return units


def extract_units(path: Path) -> list[TextUnit]:
    suffix = path.suffix.lower()
    if suffix == ".txt":
        return extract_plain_text(path)
    if suffix in {".md", ".markdown"}:
        return extract_markdown(path)
    if suffix in {".html", ".htm"}:
        return extract_html(path)
    if suffix in {".csv", ".tsv"}:
        return extract_csv(path)
    if suffix == ".docx":
        return extract_docx(path)
    if suffix == ".pptx":
        return extract_pptx(path)
    if suffix == ".xlsx":
        return extract_xlsx(path)
    raise ValueError(f"不支持的格式：{suffix}")


def has_verb_marker(value: str, markers: Iterable[str]) -> bool:
    return any(marker in value for marker in markers)


def zhi_is_legal_context(text: str, index: int, lexicon: dict) -> bool:
    before = text[:index]
    after = text[index + 1 :]
    if before.endswith("观") or before.endswith("易言"):
        return True
    return any(after.startswith(suffix) for suffix in lexicon["zhi_legal_suffixes"])


def construction_term(text: str, start: int, end: int) -> bool:
    return bool(re.search(r"(?:门窗|窗框|门框|墙面|吊顶|踢脚线|板材|防水|瓷砖|墙角|幕墙|金属条)的?$", text[:start])
                or re.match(r"(?:条|节点|工艺|部位|处|做法|线条|构造)", text[end:]))


def analyze_unit(
    unit: TextUnit,
    lexicon: dict,
    ignored_rules: set[str] | None = None,
) -> list[Finding]:
    ignored = ignored_rules or set()
    text = unit.text
    masked = mask_ignored(text)
    cleaned = clean_label(text)
    is_label = unit.kind in {"label", "header"}
    is_header = unit.kind == "header"
    # A short sentence can look like a label. Only structural headers exclude prose rules.
    track = "label" if is_label else "sentence"
    approved = cleaned in lexicon["approved"]
    if not masked.strip():
        return []
    findings: list[Finding] = []
    covered_spans: list[tuple[int, int]] = []

    def add(
        rule: str,
        severity: str,
        message: str,
        suggestion: str,
        start: int,
        end: int,
        pattern_id: str = "",
    ) -> None:
        if rule in ignored or pattern_id in ignored:
            return
        findings.append(
            Finding(
                source=unit.source,
                location=unit.location,
                rule=rule,
                severity=severity,
                message=message,
                suggestion=suggestion,
                excerpt=make_excerpt(text, start, end),
                pattern_id=pattern_id,
                track=track,
                column=start + 1,
            )
        )
        covered_spans.append((start, end))

    # 1. 已知反例优先命中，后续通用规则避开同一片段。
    known = sorted(
        lexicon["known_anti_patterns"], key=lambda item: len(item["pattern"]), reverse=True
    )
    for item in known:
        pattern = item["pattern"]
        for match in re.finditer(re.escape(pattern), masked):
            if item["id"] in {"AP-01", "AP-02"}:
                left = masked[:match.start()].rstrip()
                right = masked[match.end():].lstrip()
                if left and left[-1] not in "。！？；：:“‘「、" and not is_label:
                    continue
                if right and right[0] not in "。！？；：:，,”’」、" and cleaned != "交付物与人员":
                    continue
            if pattern == "收口" and construction_term(masked, match.start(), match.end()):
                continue
            message_by_rule = {
                "WR001_SYMBOL_CONNECTOR": "用符号代替连接词或步骤关系。",
                "WR002_COLLOQUIAL": "口语词固化为书面标签。",
                "WR003_ZHI_MISUSE": "把文言虚词“之”当作“的”使用，或语体不协调。",
                "WR004_YU_HARD_LABEL": "短标签用“与”硬拼两个名词短语，搭配关系不清。",
                "WR005_TELEGRAPHIC": "提纲式口语标签缺少完整书面表达。",
            }
            add(
                item["rule"],
                item["severity"],
                message_by_rule.get(item["rule"], "命中已知反例。"),
                lexicon["replace"].get(cleaned, item["suggestion"]) if is_label else item["suggestion"],
                match.start(),
                match.end(),
                item["id"],
            )

    # 2. 短标签“X与Y”硬拼疑似项。稳定搭配和含动词标记的标签不报。
    if is_label:
        pair_match = re.fullmatch(r"([\u4e00-\u9fff]{1,8})与([\u4e00-\u9fff]{1,8})", cleaned)
        if (
            pair_match
            and not approved
            and not has_verb_marker(cleaned, lexicon["verb_markers_in_labels"])
        ):
            yu_index = text.find("与")
            if yu_index >= 0 and not overlaps(yu_index, yu_index + 1, covered_spans):
                add(
                    "WR004_YU_HARD_LABEL",
                    "review",
                    "短标签可能把两个名词短语用“与”硬拼，搭配关系需人工确认。",
                    "写明对应关系或改为完整短语；固定搭配如“权利与义务”“交付与验收”可保留。",
                    yu_index,
                    yu_index + 1,
                )

    # 3. “之”作为“的”使用的疑似项。
    for match in re.finditer("之", masked):
        start, end = match.start(), match.end()
        if overlaps(start, end, covered_spans):
            continue
        if zhi_is_legal_context(masked, start, lexicon):
            continue
        after = masked[end:]
        business_suffix = next(
            (suffix for suffix in lexicon["zhi_business_suffixes"] if after.startswith(suffix)),
            "",
        )
        if business_suffix or is_label:
            add(
                "WR003_ZHI_MISUSE",
                "warn",
                "疑似把文言虚词“之”当作“的”使用；短标签中的“之”也需核对语体。",
                "改为现代书面语“的”或改写为完整短语；固定法言结构如“自……观之”“……之规定”可保留。",
                start,
                end,
            )

    # 4. 正式说明文字中用符号代替连接词。
    symbol_patterns = [
        (
            re.compile(r"→|←|↔|⇒|->|=>"),
            "用箭头符号连接步骤或概念。",
            "改为“完成后”“进入”“导致”等明确关系词；代码和流程图可保留。",
        ),
        (
            re.compile(r"(?<=\S)\s+[·•]\s+(?=\S)"),
            "用间隔号分隔任务、时间或字段。",
            "改为逗号、分号或完整说明；人名中的间隔号不在本规则内。",
        ),
        (
            re.compile(r"(?<=[\u4e00-\u9fffA-Za-z0-9])\s*＋\s*(?=[\u4e00-\u9fffA-Za-z0-9])"),
            "用全角加号连接并列项。",
            "改为“、”“及”或完整分句；纯计算公式可另列。",
        ),
        (
            re.compile(r"(?<=[\u4e00-\u9fff])\s*\+\s*(?=[\u4e00-\u9fff])"),
            "用加号连接中文并列项。",
            "改为“、”“及”或完整分句。",
        ),
        (
            re.compile(r"×\s*(?:N|[A-Za-z]\b)"),
            "用“×N”等速记方式表示次数或倍数。",
            "改为“按次计列（共 N 次）”或“重复 N 次”；纯算术式可保留。",
        ),
    ]
    for pattern, message, suggestion in symbol_patterns:
        for match in pattern.finditer(masked):
            if overlaps(match.start(), match.end(), covered_spans):
                continue
            add(
                "WR001_SYMBOL_CONNECTOR",
                "warn",
                message,
                suggestion,
                match.start(),
                match.end(),
            )

    # 5. 口语词与提纲体。
    for word in lexicon["hard_colloquial"]:
        for match in re.finditer(re.escape(word), masked):
            if word == "交什么" and match.start() > 0 and masked[match.start() - 1] == "提":
                continue
            if word == "收口" and construction_term(masked, match.start(), match.end()):
                continue
            if word == "这块" and re.match(r"(?:钢板|地块|地皮|土地|屏幕|电池|石|玻璃|标牌|牌|板|布|地)", masked[match.end():]):
                continue
            if overlaps(match.start(), match.end(), covered_spans):
                continue
            suggestion = "按语境改为具体、克制的书面动词或名词，并补出对象与结果。"
            if word == "收束":
                suggestion = (
                    "不用“收束”代替结论；写成完整句，写清想要达到的目的、依据、条件和下一步，"
                    "如“本节课想要达到的最终目的，是让读者能够……”。"
                )
            add(
                "WR002_COLLOQUIAL",
                "error",
                f"口语词“{word}”出现在书面材料中。",
                suggestion,
                match.start(),
                match.end(),
            )

    for item in lexicon["review_colloquial"]:
        for match in re.finditer(item["pattern"], masked):
            if overlaps(match.start(), match.end(), covered_spans):
                continue
            add(
                "WR002_COLLOQUIAL",
                "warn",
                f"“{item['label']}”可能为口语或语境不明，需人工确认。",
                item["suggestion"],
                match.start(),
                match.end(),
            )

    telegraphese_patterns = [
        (re.compile(r"按(?:这|以下)?[一二三四五六七八九十\d]+步做"), "按以下若干步骤实施。"),
        (re.compile(r"(?:找)?谁.{0,4}(?:问|要)什么"), "写明询问对象及所需材料。"),
        (re.compile(r"(?:我们|我方)(?:交|讲|做)什么"), "写明我方交付成果或说明事项。"),
    ]
    for pattern, suggestion in telegraphese_patterns:
        for match in pattern.finditer(masked):
            if overlaps(match.start(), match.end(), covered_spans):
                continue
            add(
                "WR005_TELEGRAPHIC",
                "warn",
                "短标签采用提问式提纲体，书面表达不完整。",
                suggestion,
                match.start(),
                match.end(),
            )

    # 6. 缺少对象、依据或期限的空泛表述。
    for term in lexicon["vague_terms"]:
        for match in re.finditer(re.escape(term), masked):
            if overlaps(match.start(), match.end(), covered_spans):
                continue
            add(
                "WR007_VAGUE_REFERENCE",
                "warn",
                f"“{term}”缺少具体对象、依据或期限。",
                "补齐具体主体、文件名称或日期；如为原文引用，请在人工检查中记录保留理由。",
                match.start(),
                match.end(),
            )

    # 7. 替换符、私用区字符、零宽字符、罕见扩展汉字。
    for index, char in enumerate(text):
        codepoint = ord(char)
        if char == "\ufffd" or 0xE000 <= codepoint <= 0xF8FF or 0x200B <= codepoint <= 0x200D or codepoint == 0xFEFF:
            add(
                "WR006_CHARACTER",
                "error",
                "发现替换符、私用区字符或零宽字符，疑似乱码、OCR 失真或不可见字符。",
                "核对原文并替换为规范汉字；不得保留不可见字符。",
                index,
                index + 1,
            )
        elif 0x3400 <= codepoint <= 0x4DBF or codepoint > 0xFFFF:
            add(
                "WR006_CHARACTER",
                "warn",
                "发现罕见扩展汉字，需人工确认是否为生造字、专名用字或 OCR 错误。",
                "对照权威原文、专名表或手写稿核验；不能确认时标为待核。",
                index,
                index + 1,
            )

    # Independent rules, identified by stable IDs. Never replace text in the source.
    for spec, pattern in lexicon["checks"]:
        if spec["scope"] == "label" and (not is_label or approved):
            continue
        if spec["scope"] == "sentence" and is_header:
            continue
        for match in pattern.finditer(masked):
            start, end = match.span()
            # An exact historical example already has a specific remedy.
            if any(f.pattern_id.startswith("AP-") and f.column <= start + 1
                   and start < f.column - 1 + next(len(k["pattern"]) for k in known if k["id"] == f.pattern_id)
                   and SEVERITY_ORDER[f.severity] >= SEVERITY_ORDER[spec["level"]] for f in findings):
                continue
            add(spec["id"], spec["level"], spec["name"],
                spec["advice"] + " " + spec["exception"], start, end)

    mode = lexicon["label_mode"]
    if (mode == "all" and is_label or mode == "headers" and is_header) and not approved:
        if re.search(r"[\u3400-\u9fff]", masked) and not any(f.severity == "error" for f in findings):
            add("LABEL_NEW", "review", "标签尚未核准",
                lexicon["replace"].get(cleaned, "核对字段含义及习惯用法。确认后可写入本项目标签表。"),
                0, len(text))
    if re.search(r"〔[^〕]{0,20}(?:待核|待补|待定|待填)[^〕]{0,20}〕", masked):
        add("MISSING", "review", "有待补事实", "核对原件或请经办人补充后再对外定稿。", 0, len(text))

    # Preserve separate occurrences of the same phrase in a paragraph.
    deduped: list[Finding] = []
    seen: set[tuple] = set()
    for finding in findings:
        key = (finding.source, finding.location, finding.rule, finding.excerpt, finding.column)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(finding)
    return deduped


def iter_target_files(paths: Iterable[Path]) -> tuple[list[Path], list[Path]]:
    supported: list[Path] = []
    unsupported: list[Path] = []
    for path in paths:
        if path.is_file():
            if path.suffix.lower() in SUPPORTED_SUFFIXES:
                supported.append(path)
            else:
                unsupported.append(path)
            continue
        if not path.is_dir():
            unsupported.append(path)
            continue
        for candidate in sorted(path.rglob("*")):
            if not candidate.is_file():
                continue
            if any(part in SKIP_DIRS for part in candidate.parts):
                continue
            if candidate.suffix.lower() in SUPPORTED_SUFFIXES:
                supported.append(candidate)
            else:
                unsupported.append(candidate)
    return supported, unsupported


def summarize_unsupported(paths: Iterable[Path]) -> dict[str, dict]:
    summary: dict[str, dict] = {}
    for path in paths:
        suffix = path.suffix.lower() or "（无扩展名）"
        entry = summary.setdefault(suffix, {"count": 0, "examples": []})
        entry["count"] += 1
        if len(entry["examples"]) < 3:
            entry["examples"].append(str(path))
    return summary


def build_report(
    findings: list[Finding],
    scanned_files: list[Path],
    units: list[TextUnit],
    unsupported_files: list[Path],
) -> dict:
    severity_counts = {
        "error": sum(1 for item in findings if item.severity == "error"),
        "warn": sum(1 for item in findings if item.severity == "warn"),
        "review": sum(1 for item in findings if item.severity == "review"),
    }
    return {
        "tool": "written-rigor-zh lint_text.py",
        "version": VERSION,
        "summary": {
            "scanned_files": len(scanned_files),
            "text_units": len(units),
            "findings": len(findings),
            "severity": severity_counts,
            "unsupported_files": len(unsupported_files),
        },
        "scanned_files": [str(path) for path in scanned_files],
        "unsupported": summarize_unsupported(unsupported_files),
        "findings": [item.as_dict() for item in findings],
    }


def _md_cell(value: str) -> str:
    return value.replace("\\", "\\\\").replace("|", "\\|").replace("\n", "<br>")


def render_markdown(report: dict) -> str:
    summary = report["summary"]
    lines = [
        "# 书面语扫描报告",
        "",
        f"- 工具版本：`{report['version']}`",
        f"- 已扫描文件：{summary['scanned_files']} 个",
        f"- 已扫描文本单元：{summary['text_units']} 个",
        f"- 本次检查为{ '内容初筛' if report.get('stage') == 'draft' else '成稿复核' }。",
        f"- 必须修改 {summary['severity']['error']} 条，建议修改 {summary['severity']['warn']} 条，人工确认 {summary['severity']['review']} 条。",
        f"- 未覆盖文件：{summary['unsupported_files']} 个",
        "",
        "> 本报告是确定性初筛。`warn` 不是自动判错，须结合语境作搭配检验和冷读；"
        "未覆盖格式不得写成已扫描。",
        "",
    ]
    if report["unsupported"]:
        lines.extend(["## 未覆盖文件", ""])
        for suffix, info in sorted(report["unsupported"].items()):
            examples = "；".join(info["examples"])
            lines.append(f"- `{suffix}`：{info['count']} 个。示例：{examples}")
        lines.append("")
    lines.extend(["## 检查明细", ""])
    if not report["findings"]:
        lines.append("未发现命中项。")
        lines.append("")
        return "\n".join(lines)
    lines.extend(
        [
            "| 级别 | 规则 | 位置 | 原文片段 | 问题 | 修改建议 |",
            "|---|---|---|---|---|---|",
        ]
    )
    for item in report["findings"]:
        rule = item["rule"]
        if item.get("pattern_id"):
            rule += f"（{item['pattern_id']}）"
        lines.append(
            "| "
            + " | ".join(
                [
                    LEVELS[item["severity"]] + ("（标签）" if item["track"] == "label" else "（正文）"),
                    _md_cell(rule),
                    _md_cell(f"{item['source']} / {item['location']} 第 {item['column']} 字"),
                    _md_cell(item["excerpt"]),
                    _md_cell(item["message"]),
                    _md_cell(item["suggestion"]),
                ]
            )
            + " |"
        )
    lines.append("")
    return "\n".join(lines)


def compare_limits(old: list[TextUnit], new: list[TextUnit]) -> list[Finding]:
    """Conservative counts only. No semantic equivalence is inferred."""
    result = []
    before = "\n".join(mask_ignored(u.text) for u in old)
    after = "\n".join(mask_ignored(u.text) for u in new)
    for word in ("不得", "未经", "尚未", "禁止", "除外", "仅限", "不构成", "方可",
                 "无须", "无需", "不承担", "不包括", "不含", "以双方确认", "应当", "可以"):
        a, b = before.count(word), after.count(word)
        if a == b:
            continue
        ref = next(u for u in (old if a > b else new) if word in u.text)
        result.append(Finding(ref.source, ref.location, "LIMIT_CHANGE", "review",
                              f"“{word}”出现次数从 {a} 变为 {b}。",
                              "对照两稿逐项检查权限、前提和例外。此处仅列首个相关位置。",
                              make_excerpt(ref.text, ref.text.index(word), ref.text.index(word)+len(word)),
                              track="sentence", column=ref.text.index(word)+1))
    return result


def run_scan(
    paths: list[Path],
    lexicon: dict,
    ignored_rules: set[str],
    baseline: Path | None = None,
) -> tuple[dict, list[Path]]:
    supported, unsupported = iter_target_files(paths)
    units: list[TextUnit] = []
    scanned_files: list[Path] = []
    for path in supported:
        try:
            if path.suffix.lower() in {".docx", ".pptx", ".xlsx"}:
                # Partial extraction of a corrupt archive cannot establish coverage.
                with ZipFile(path) as package:
                    required = {".docx": "word/document.xml", ".pptx": "ppt/slides/slide",
                                ".xlsx": "xl/worksheets/sheet"}[path.suffix.lower()]
                    if not any(n.startswith(required) and n.endswith(".xml") for n in package.namelist()):
                        raise ValueError("缺少正文部件")
                    for name in package.namelist():
                        if name.endswith((".xml", ".rels")):
                            ET.fromstring(package.read(name))
            file_units = extract_units(path)
            if not file_units:
                unsupported.append(path)
                continue
        except (OSError, ValueError, KeyError, BadZipFile, ET.ParseError, csv.Error):
            unsupported.append(path)
            continue
        scanned_files.append(path)
        units.extend(file_units)

    findings: list[Finding] = []
    for unit in units:
        findings.extend(analyze_unit(unit, lexicon, ignored_rules))
    if baseline and units:
        old = extract_units(baseline)
        if not old:
            raise ValueError("原稿未提取到文字。")
        findings.extend(compare_limits(old, units))
    return build_report(findings, scanned_files, units, unsupported), unsupported


def _write_minimal_docx(path: Path, text: str) -> None:
    with ZipFile(path, "w") as archive:
        archive.writestr(
            "word/document.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>",
        )


def _write_minimal_pptx(path: Path, text: str) -> None:
    with ZipFile(path, "w") as archive:
        archive.writestr(
            "ppt/slides/slide1.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            f"<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r><a:t>{text}</a:t></a:r></a:p>"
            "</p:txBody></p:sp></p:spTree></p:cSld></p:sld>",
        )


def _write_minimal_xlsx(path: Path, text: str) -> None:
    with ZipFile(path, "w") as archive:
        archive.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="测试表" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            'Target="worksheets/sheet1.xml"/></Relationships>',
        )
        archive.writestr(
            "xl/sharedStrings.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f"<si><t>{text}</t></si></sst>",
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<sheetData><row r="1"><c r="A1" t="s"><v>0</v></c></row></sheetData></worksheet>',
        )


def run_self_test() -> int:
    lexicon = load_lexicon()
    with TESTS_PATH.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)

    failures: list[str] = []
    pair_count = 0
    ids = set()
    for spec, pattern in lexicon["checks"]:
        key = spec["id"]
        if (key in ids or spec["scope"] not in {"label", "sentence", "both"}
                or spec["level"] not in LEVELS or not spec["exception"] or not spec["advice"]
                or not 3 <= len(spec["pairs"]) <= 5):
            failures.append(f"{key} 的编号、范围、级别、修改方法或例句数错误")
        ids.add(key)
        for before, after in spec["pairs"]:
            pair_count += 1
            seen = analyze_unit(TextUnit("exam", key, before, classify_kind(before)), lexicon)
            if not pattern.search(before) or not seen:
                failures.append(f"{key} 反例未识别 {before}")
            revised = analyze_unit(TextUnit("exam", key, after, classify_kind(after)), lexicon)
            if any(f.rule != "MISSING" for f in revised):
                failures.append(f"{key} 改句仍命中 {after} {[f.rule for f in revised]}")
    if len(ids) < 30:
        failures.append("反例库不足30种")
    negative_count = 0
    positive_count = 0
    for case in payload["cases"]:
        case_id = case["id"]
        text = case["text"]
        expected = case.get("expect", [])
        min_severity = case.get("min_severity", "none")
        unit = TextUnit("self-test", case_id, text, classify_kind(text))
        findings = analyze_unit(unit, lexicon)
        rules = {item.rule for item in findings}
        if expected:
            positive_count += 1
            missing = [rule for rule in expected if rule not in rules]
            if missing:
                failures.append(f"{case_id}: 未命中 {missing}，实际 {sorted(rules)}")
            if min_severity != "none":
                highest = max(
                    (SEVERITY_ORDER.get(item.severity, 0) for item in findings),
                    default=0,
                )
                if highest < SEVERITY_ORDER[min_severity]:
                    failures.append(
                        f"{case_id}: 级别不足，期望至少 {min_severity}，实际 {findings}"
                    )
        else:
            negative_count += 1
            if findings:
                failures.append(
                    f"{case_id}: 正例误报 {[(item.rule, item.excerpt) for item in findings]}"
                )

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_root = Path(temp_dir)
        fixtures = [
            ("case.docx", _write_minimal_docx, "对象与归属", "WR004_YU_HARD_LABEL"),
            ("case.pptx", _write_minimal_pptx, "收口", "WR002_COLLOQUIAL"),
            ("case.xlsx", _write_minimal_xlsx, "初稿→一审", "WR001_SYMBOL_CONNECTOR"),
        ]
        for name, writer, sample, expected_rule in fixtures:
            fixture_path = temp_root / name
            writer(fixture_path, sample)
            fixture_units = extract_units(fixture_path)
            fixture_findings = [
                finding
                for unit in fixture_units
                for finding in analyze_unit(unit, lexicon)
            ]
            if not any(item.rule == expected_rule for item in fixture_findings):
                failures.append(
                    f"{name}: 容器提取未命中 {expected_rule}，提取文本 {[u.text for u in fixture_units]}"
                )

        alt_path = temp_root / "alt.docx"
        with ZipFile(alt_path, "w") as archive:
            archive.writestr(
                "word/document.xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
                'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
                '<w:body><w:p><w:r><w:t>正文正常</w:t></w:r>'
                '<wp:docPr id="1" name="pic" descr="对象与归属"/></w:p></w:body></w:document>',
            )
        alt_findings = [
            finding
            for unit in extract_docx(alt_path)
            for finding in analyze_unit(unit, lexicon)
        ]
        if not any(item.rule == "WR004_YU_HARD_LABEL" for item in alt_findings):
            failures.append("alt.docx: 替代文本未进入扫描")

        html_path = temp_root / "case.html"
        html_path.write_text(
            "<html><body><p>交付物与人</p><pre>收口</pre><script>初稿→一审</script></body></html>",
            encoding="utf-8",
        )
        html_findings = [
            finding for unit in extract_html(html_path) for finding in analyze_unit(unit, lexicon)
        ]
        html_rules = [item.rule for item in html_findings]
        if "WR004_YU_HARD_LABEL" not in html_rules or "WR002_COLLOQUIAL" in html_rules:
            failures.append(f"HTML 提取或跳过规则失败：{html_rules}")

        markdown_path = temp_root / "case.md"
        markdown_path.write_text(
            "```text\n初稿→一审\n```\n\n"
            "行内代码 `收口` 与链接 https://example.com/a→b 均应跳过。\n\n"
            "第 1 周，2 天。\n",
            encoding="utf-8",
        )
        md_findings = [
            finding
            for unit in extract_markdown(markdown_path)
            for finding in analyze_unit(unit, lexicon)
        ]
        if md_findings:
            failures.append(f"Markdown 跳过规则失败：{[(x.rule, x.excerpt) for x in md_findings]}")

    if failures:
        print("自检失败：")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print(
        f"自检通过：{len(ids)} 种模式、{pair_count} 组对照、{positive_count} 条反例、{negative_count} 条正例、"
        "3 种 Office 容器、替代文本、HTML/Markdown 跳过规则。"
    )
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="扫描中文书面材料中的搭配生造、口语标签、符号代连接词和生僻字符。"
    )
    parser.add_argument("paths", nargs="*", help="待扫描的文件或目录。")
    parser.add_argument(
        "--format",
        choices=("md", "json"),
        default="md",
        help="输出格式，默认 md。",
    )
    parser.add_argument("--output", help="写入报告的文件路径；不提供时输出到终端。")
    parser.add_argument(
        "--fail-on",
        choices=("error", "warn", "review", "never"),
        default="error",
        help="达到哪个级别时返回非零退出码；严格交付可用 warn。",
    )
    parser.add_argument(
        "--ignore-rules",
        default="",
        help="逗号分隔的规则编号，例如 WR007_VAGUE_REFERENCE。",
    )
    parser.add_argument(
        "--strict-coverage",
        action="store_true",
        help="存在未覆盖格式或无法解析文件时返回非零退出码。",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="运行内置正反例和 Office/HTML 提取回归测试。",
    )
    parser.add_argument("--stage", choices=("draft", "final"), default="final",
                        help="初稿优先处理表达，成稿另查未核准表头。")
    parser.add_argument("--labels", choices=("headers", "all", "off"),
                        help="未核准标签提示范围。all 包括推断的短标签。")
    parser.add_argument("--allow-labels", type=Path, help="本地确认的标签文件，每行一项，精确匹配。")
    parser.add_argument("--baseline", type=Path, help="对照一个原件，提示限定词次数的变化。")
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    return parser.parse_args(argv)


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    args = parse_args(argv)
    if args.self_test:
        return run_self_test()
    if not args.paths:
        print("请提供至少一个待扫描文件或目录，或使用 --self-test。", file=sys.stderr)
        return 2

    lexicon = load_lexicon()
    lexicon["label_mode"] = args.labels or ("headers" if args.stage == "draft" else "all")
    if args.allow_labels:
        try:
            lexicon["approved"].update(x.strip() for x in args.allow_labels.read_text(encoding="utf-8-sig").splitlines() if x.strip())
        except (OSError, UnicodeError) as exc:
            print(f"无法读取标签表 {exc}", file=sys.stderr)
            return 2
    paths = [Path(item) for item in args.paths]
    if args.baseline and (len(paths) != 1 or not paths[0].is_file() or not args.baseline.is_file()):
        print("原稿对照需要一份原件和一份改稿。", file=sys.stderr)
        return 2
    if args.output and any(p and p.resolve() == Path(args.output).resolve()
                           for p in (args.baseline, args.allow_labels)):
        print("报告不能覆盖原稿或标签表。", file=sys.stderr)
        return 2
    if args.output and any(Path(args.output).resolve() == p.resolve() or
                           (p.is_dir() and Path(args.output).resolve().is_relative_to(p.resolve()))
                           for p in paths):
        print("报告请另存至输入文件和被检目录之外。", file=sys.stderr)
        return 2
    missing = [str(path) for path in paths if not path.exists()]
    if missing:
        print("路径不存在：" + "；".join(missing), file=sys.stderr)
        return 2

    ignored_rules = {
        item.strip() for item in args.ignore_rules.split(",") if item.strip()
    }
    try:
        report, unsupported = run_scan(paths, lexicon, ignored_rules, args.baseline)
    except (OSError, ValueError, KeyError, BadZipFile, ET.ParseError, csv.Error) as exc:
        print(f"原稿对照失败 {exc}", file=sys.stderr)
        return 2
    if args.baseline:
        if unsupported:
            print("对照失败，改稿未提取到文字。", file=sys.stderr)
            return 2
        report["baseline"] = str(args.baseline)
    report.update(stage=args.stage, labels=lexicon["label_mode"], ignored_rules=sorted(ignored_rules))
    rendered = (
        json.dumps(report, ensure_ascii=False, indent=2)
        if args.format == "json"
        else render_markdown(report)
    )
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered, encoding="utf-8")
    else:
        print(rendered)

    counts = report["summary"]["severity"]
    if args.strict_coverage and (unsupported or not report["scanned_files"]):
        return 2
    if args.fail_on != "never" and any(
        count and SEVERITY_ORDER[level] >= SEVERITY_ORDER[args.fail_on]
        for level, count in counts.items()
    ):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
