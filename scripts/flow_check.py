#!/usr/bin/env python3
"""检查中文书面材料的句内连接、段落承接和压缩变化。

只使用 Python 标准库，读取 TXT、Markdown 和 DOCX 正文段落，不修改被检文件。
输出均为人工复核线索，不自动判定文章逻辑成立。
"""

from __future__ import annotations

import argparse
from collections import Counter, OrderedDict
from dataclasses import dataclass
import difflib
import json
from pathlib import Path
import re
import statistics
import sys
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile


VERSION = "1.9.0"
HAN_RE = re.compile(r"[\u4e00-\u9fff]")
SENTENCE_RE = re.compile(r"[^。！？!?\n]+(?:[。！？!?]+[”’」』）)]*)?")
LIST_RE = re.compile(r"^(?:[-*+]|\d+[.、)]|[（(]\d+[）)])\s+")
YI_RE = re.compile(r"一[个份项次条位件张段发声步天层套批群道场样招拍口趟番阵类些点下]")
MAX_SHOW = 20

STOP_CHARS = set(
    "的了和与在为应是可将由对向于及或并但而以其该此所者等本按经后前中内时"
    "如有未不也均即就才更最又再还只仅否"
)

CONNECTORS = [
    ("因为", "原因", r"因为"),
    ("由于", "原因", r"由于"),
    ("鉴于", "原因", r"鉴于"),
    ("究其原因", "原因", r"究其原因"),
    ("所以", "结果", r"所以"),
    ("因此", "结果", r"因此"),
    ("故此", "结果", r"故此"),
    ("据此", "结果", r"据此"),
    ("由此", "结果", r"由此"),
    ("从而", "结果", r"从而"),
    ("以致", "结果", r"以致"),
    ("致使", "结果", r"致使"),
    ("但是", "转折让步", r"但是"),
    ("然而", "转折让步", r"然而"),
    ("不过", "转折让步", r"不过"),
    ("反之", "转折让步", r"反之"),
    ("尽管如此", "转折让步", r"尽管如此"),
    ("即便如此", "转折让步", r"即便如此"),
    ("如果", "条件", r"如果"),
    ("倘若", "条件", r"倘若"),
    ("凡", "条件", r"凡"),
    ("除非", "条件", r"除非"),
    ("只要", "条件", r"只要"),
    ("只有", "条件", r"只有"),
    ("否则", "条件", r"否则"),
    ("一旦", "条件", r"一旦"),
    ("同时", "并列递进", r"同时"),
    ("此外", "并列递进", r"此外"),
    ("另外", "并列递进", r"另外"),
    ("并且", "并列递进", r"并且"),
    ("进而", "并列递进", r"进而"),
    ("而且", "并列递进", r"而且"),
    ("以及", "并列递进", r"以及"),
    ("一方面", "并列递进", r"一方面"),
    ("另一方面", "并列递进", r"另一方面"),
    ("为了", "目的", r"为了"),
    ("以便", "目的", r"以便"),
    ("以期", "目的", r"以期"),
    ("仅限", "限定", r"仅限"),
    ("仅限于", "限定", r"仅限于"),
    ("以……为限", "限定", r"以[^，。！？；\n]{1,14}为限"),
    ("任何", "限定", r"任何"),
    ("全部", "限定", r"全部"),
    ("均须", "限定", r"均须"),
    ("均应", "限定", r"均应"),
    ("所称", "解释", r"所称"),
    ("系指", "解释", r"系指"),
    ("是指", "解释", r"是指"),
    ("即指", "解释", r"即指"),
    ("综上", "总结", r"综上"),
    ("总之", "总结", r"总之"),
    ("综合上述", "总结", r"综合上述"),
]
CONNECTOR_PATTERNS = [
    (name, category, re.compile(pattern)) for name, category, pattern in CONNECTORS
]
LITERAL_STARTERS = sorted(
    [name for name, _, _ in CONNECTORS if "……" not in name],
    key=len,
    reverse=True,
)
EXPLICIT_STARTERS = LITERAL_STARTERS + ["为此", "上述", "前述"]
REFERENCE_RE = re.compile(r"(?:^|[，；：])\s*(?:该等|该|其|此|上述|前述|其中|分别|另行)")
CATEGORY_ORDER = ["原因", "结果", "转折让步", "条件", "并列递进", "目的", "限定", "解释", "总结"]


@dataclass
class Paragraph:
    location: str
    text: str


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def han_count(text: str) -> int:
    return len(HAN_RE.findall(text))


def split_sentences(text: str) -> list[str]:
    out = []
    for match in SENTENCE_RE.findall(text):
        sentence = match.strip()
        if sentence and han_count(sentence):
            out.append(sentence)
    return out


def _docx_paragraph_text(element: ET.Element) -> str:
    return "".join(
        node.text or ""
        for node in element.iter()
        if local_name(node.tag) == "t"
    ).strip()


def read_docx_paragraphs(path: Path) -> list[Paragraph]:
    """读取正文段落，跳过表格单元格；表格以字段为主，不做段落承接判断。"""
    with ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    body = next((node for node in root.iter() if local_name(node.tag) == "body"), root)
    texts: list[str] = []

    def walk(node: ET.Element) -> None:
        for child in node:
            name = local_name(child.tag)
            if name == "tbl":
                continue
            if name == "p":
                text = _docx_paragraph_text(child)
                if text:
                    texts.append(text)
                continue
            walk(child)

    walk(body)
    return [
        Paragraph(f"正文第 {index} 段", text)
        for index, text in enumerate(texts, 1)
    ]


def _read_line_blocks(path: Path, markdown: bool) -> list[Paragraph]:
    paragraphs: list[Paragraph] = []
    current: list[str] = []
    start_line = 0
    in_fence = False
    fence_marker = ""

    def flush() -> None:
        nonlocal current, start_line
        if current:
            text = " ".join(part.strip() for part in current if part.strip()).strip()
            if text and han_count(text):
                paragraphs.append(Paragraph(f"第 {start_line} 行", text))
        current = []
        start_line = 0

    for line_number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        stripped = raw.strip()
        if markdown and (stripped.startswith("```") or stripped.startswith("~~~")):
            marker = stripped[:3]
            if not in_fence:
                in_fence = True
                fence_marker = marker
                flush()
            elif marker == fence_marker:
                in_fence = False
            continue
        if in_fence:
            continue
        if not stripped:
            flush()
            continue
        if stripped.startswith("|"):
            flush()
            continue
        if markdown and stripped.startswith("#"):
            flush()
            continue
        if markdown and LIST_RE.match(stripped):
            flush()
            text = LIST_RE.sub("", stripped, count=1).strip()
            if text and han_count(text):
                paragraphs.append(Paragraph(f"第 {line_number} 行", text))
            continue
        if not markdown and LIST_RE.match(stripped):
            flush()
            text = LIST_RE.sub("", stripped, count=1).strip()
            if text and han_count(text):
                paragraphs.append(Paragraph(f"第 {line_number} 行", text))
            continue
        if not current:
            start_line = line_number
        current.append(stripped)
    flush()
    return paragraphs


def read_paragraphs(path: Path) -> list[Paragraph]:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        paragraphs = read_docx_paragraphs(path)
    elif suffix in {".md", ".markdown"}:
        paragraphs = _read_line_blocks(path, markdown=True)
    elif suffix == ".txt":
        paragraphs = _read_line_blocks(path, markdown=False)
    else:
        raise ValueError("flow_check 仅支持 TXT、Markdown 和 DOCX 正文。")
    return paragraphs


NAVIGATION_PHRASES = [
    "这一页", "本页", "这一节", "本节", "这一部分", "这一块",
    "这一讲", "本讲", "这一章", "本章",
]


def sentence_entries(paragraphs: list[Paragraph]) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    for paragraph in paragraphs:
        if han_count(paragraph.text) < 8:
            continue
        for sentence in split_sentences(paragraph.text):
            if han_count(sentence) >= 3:
                entries.append((paragraph.location, sentence))
    return entries


def analyze_openings(path: Path) -> dict:
    """List repeated navigation openers and long repeated sentence prefixes."""
    entries = sentence_entries(read_paragraphs(path))
    navigation: list[dict] = []
    for phrase in NAVIGATION_PHRASES:
        hits = [
            {"location": location, "opening": sentence}
            for location, sentence in entries
            if sentence.startswith(phrase)
        ]
        if len(hits) >= 3:
            navigation.append(
                {"prefix": phrase, "count": len(hits), "examples": hits[:3]}
            )
    navigation.sort(key=lambda item: (-item["count"], -len(item["prefix"])))
    counter = Counter(sentence[:8] for _, sentence in entries if len(sentence) >= 8)
    long_repeats: list[dict] = []
    for prefix, count in counter.most_common():
        if count < 3:
            break
        examples = [
            {"location": location, "opening": sentence}
            for location, sentence in entries
            if sentence.startswith(prefix)
        ]
        long_repeats.append(
            {"prefix": prefix, "count": count, "examples": examples[:3]}
        )
    return {
        "sentence_count": len(entries),
        "navigation_openers": navigation,
        "repeated_long_openers": long_repeats[:10],
    }


def connector_counts(text: str) -> dict[str, int]:
    return {
        name: len(pattern.findall(text))
        for name, _, pattern in CONNECTOR_PATTERNS
    }


def starter_of(sentence: str) -> str:
    cleaned = re.sub(r"^[\s，。；：“”‘’（）()、]+", "", sentence)
    for name in LITERAL_STARTERS:
        if cleaned.startswith(name):
            return name
    return ""


def analyze_connectors(sentences: list[str]) -> dict:
    text = "\n".join(sentences)
    counts = connector_counts(text)
    categories = {name: 0 for name in CATEGORY_ORDER}
    for name, category, _ in CONNECTOR_PATTERNS:
        categories[category] += counts[name]
    starters = Counter(starter_of(sentence) for sentence in sentences if starter_of(sentence))
    repeated = [
        {"connector": name, "count": count}
        for name, count in starters.most_common()
        if count >= 3
    ]
    adjacent: list[dict] = []
    for index in range(len(sentences) - 1):
        first = starter_of(sentences[index])
        second = starter_of(sentences[index + 1])
        if first and first == second:
            adjacent.append(
                {
                    "connector": first,
                    "sentences": [sentences[index], sentences[index + 1]],
                }
            )
    return {
        "counts": {name: value for name, value in counts.items() if value},
        "categories": categories,
        "starter_counts": dict(starters),
        "repeated_starters": repeated,
        "adjacent_same_starters": adjacent,
    }


def content_bigrams(text: str) -> set[str]:
    result: set[str] = set()
    for run in re.findall(r"[\u4e00-\u9fff]+", text):
        for index in range(len(run) - 1):
            pair = run[index:index + 2]
            if not (set(pair) & STOP_CHARS):
                result.add(pair)
    return result


def explicit_starter(sentence: str) -> str:
    cleaned = re.sub(r"^[\s，。；：“”‘’（）()、]+", "", sentence)
    for word in EXPLICIT_STARTERS:
        if cleaned.startswith(word):
            return word
    return ""


def is_prose_paragraph(paragraph: Paragraph) -> bool:
    return han_count(paragraph.text) >= 12 and (
        bool(re.search(r"[。！？!?；;]", paragraph.text)) or han_count(paragraph.text) >= 36
    )


def analyze_bridges(paragraphs: list[Paragraph]) -> list[dict]:
    substantive = [item for item in paragraphs if is_prose_paragraph(item)]
    bridges: list[dict] = []
    for left, right in zip(substantive, substantive[1:]):
        left_sentences = split_sentences(left.text)
        right_sentences = split_sentences(right.text)
        if not left_sentences or not right_sentences:
            continue
        closing = left_sentences[-1]
        opening = right_sentences[0]
        shared = sorted(content_bigrams(closing) & content_bigrams(opening))
        connector = explicit_starter(opening)
        if shared:
            status = "有共同词"
        elif connector:
            status = "有显性连接词"
        else:
            status = "需人工确认"
        bridges.append(
            {
                "from": left.location,
                "to": right.location,
                "closing": closing,
                "opening": opening,
                "shared_terms": shared[:8],
                "explicit_starter": connector,
                "status": status,
            }
        )
    return bridges


def analyze_references(paragraphs: list[Paragraph]) -> list[dict]:
    hits: list[dict] = []
    for paragraph in paragraphs:
        for sentence in split_sentences(paragraph.text):
            match = REFERENCE_RE.search(sentence)
            if not match:
                continue
            word = match.group(0).strip("，；： ")
            hits.append(
                {
                    "location": paragraph.location,
                    "word": word,
                    "sentence": sentence,
                }
            )
    return hits


def basic_stats(paragraphs: list[Paragraph]) -> dict:
    sentences = [
        sentence
        for paragraph in paragraphs
        for sentence in split_sentences(paragraph.text)
    ]
    lengths = [han_count(sentence) for sentence in sentences]
    text = "\n".join(paragraph.text for paragraph in paragraphs)
    return {
        "paragraphs": len(paragraphs),
        "sentences": len(sentences),
        "characters": han_count(text),
        "average_sentence_characters": round(statistics.mean(lengths), 1) if lengths else 0,
        "short_sentences_le_10": sum(1 for value in lengths if value <= 10),
        "long_sentences_ge_45": sum(1 for value in lengths if value >= 45),
        "commas": text.count("，") + text.count(","),
        "semicolons": text.count("；") + text.count(";"),
        "one_measure_words": len(YI_RE.findall(text)),
    }


def read_outline(path: Path) -> tuple[str, list[str]]:
    claim = ""
    chain: list[str] = []
    section = ""
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            section = line.lstrip("#").strip()
            continue
        if line.startswith(("（", "(", "<!--", ">")):
            continue
        if "一句话主张" in section and not claim:
            claim = line.lstrip("-* ").strip()
            continue
        if ("因果链" in section or "决定链" in section) and re.match(
            r"^(\d+[.、)]|[-*])\s+", line
        ):
            item = re.sub(r"^(\d+[.、)]|[-*])\s+", "", line).strip()
            if item and not item.startswith(("（", "(")):
                chain.append(item)
    return claim, chain


def compare_outline(paragraphs: list[Paragraph], outline_path: Path) -> dict:
    claim, chain = read_outline(outline_path)
    substantive = [item for item in paragraphs if is_prose_paragraph(item)]
    mapping: list[dict] = []
    for paragraph in substantive:
        grams = content_bigrams(paragraph.text)
        if not chain:
            continue
        scored = [
            (len(grams & content_bigrams(item)), index + 1, item)
            for index, item in enumerate(chain)
        ]
        best_score, best_index, best_item = max(scored, key=lambda row: (row[0], -row[1]))
        mapping.append(
            {
                "location": paragraph.location,
                "case_step": best_index if best_score >= 2 else None,
                "shared_terms": sorted(grams & content_bigrams(best_item))[:6],
                "case_text": best_item,
                "status": "已对应" if best_score >= 2 else "未对应到提纲条目",
            }
        )
    result: dict = {"claim": claim, "chain": chain, "paragraphs": mapping}
    if substantive:
        first_grams = content_bigrams(substantive[0].text)
        last_grams = content_bigrams(substantive[-1].text)
        claim_grams = content_bigrams(claim)
        result["opening_overlap"] = sorted(first_grams & claim_grams)[:8]
        result["closing_overlap"] = sorted(last_grams & claim_grams)[:8]
    return result


def sentence_pairs(old: list[str], new: list[str]) -> list[tuple[str, str]]:
    matcher = difflib.SequenceMatcher(None, old, new, autojunk=False)
    pairs: list[tuple[str, str]] = []
    for tag, old_start, old_end, new_start, new_end in matcher.get_opcodes():
        if tag != "replace":
            continue
        used: set[int] = set()
        for left_index in range(old_start, old_end):
            best_score, best_index = 0.0, None
            for right_index in range(new_start, new_end):
                if right_index in used:
                    continue
                score = difflib.SequenceMatcher(
                    None, old[left_index], new[right_index]
                ).ratio()
                if score > best_score:
                    best_score, best_index = score, right_index
            if best_index is not None and best_score >= 0.45:
                used.add(best_index)
                pairs.append((old[left_index], new[best_index]))
    return pairs


def compare_before(before_path: Path, paragraphs: list[Paragraph]) -> dict:
    old_paragraphs = read_paragraphs(before_path)
    old_sentences = [
        sentence
        for paragraph in old_paragraphs
        for sentence in split_sentences(paragraph.text)
    ]
    new_sentences = [
        sentence
        for paragraph in paragraphs
        for sentence in split_sentences(paragraph.text)
    ]
    pairs = sentence_pairs(old_sentences, new_sentences)
    removed_one: list[dict] = []
    comma_drops: list[dict] = []
    for before, after in pairs:
        old_yi = YI_RE.findall(before)
        new_yi = YI_RE.findall(after)
        if len(new_yi) < len(old_yi):
            removed = list((Counter(old_yi) - Counter(new_yi)).elements())
            if removed:
                removed_one.append(
                    {"before": before, "after": after, "removed": removed}
                )
        old_commas = before.count("，") + before.count(",")
        new_commas = after.count("，") + after.count(",")
        if new_commas < old_commas:
            comma_drops.append(
                {"before": before, "after": after, "removed": old_commas - new_commas}
            )
    old_counts = connector_counts("\n".join(old_sentences))
    new_counts = connector_counts("\n".join(new_sentences))
    old_categories = {name: 0 for name in CATEGORY_ORDER}
    new_categories = {name: 0 for name in CATEGORY_ORDER}
    for name, category, _ in CONNECTOR_PATTERNS:
        old_categories[category] += old_counts[name]
        new_categories[category] += new_counts[name]
    category_changes: dict[str, dict[str, int]] = {}
    for category in CATEGORY_ORDER:
        old_count, new_count = old_categories[category], new_categories[category]
        if old_count == new_count:
            continue
        category_changes[category] = {"before": old_count, "after": new_count}
    return {
        "changed_sentence_pairs": len(pairs),
        "removed_one_measure_words": removed_one[:8],
        "removed_one_measure_word_count": sum(len(item["removed"]) for item in removed_one),
        "comma_drop_pairs": comma_drops[:6],
        "comma_drop_pair_count": len(comma_drops),
        "connector_changes": category_changes,
        "before_stats": basic_stats(old_paragraphs),
        "after_stats": basic_stats(paragraphs),
    }


def analyze(path: Path, before: Path | None = None, outline: Path | None = None) -> dict:
    paragraphs = read_paragraphs(path)
    if not paragraphs:
        raise ValueError("未读到可用于承接分析的正文段落。DOCX 表格单元格不参与此项分析。")
    sentences = [
        sentence
        for paragraph in paragraphs
        for sentence in split_sentences(paragraph.text)
    ]
    bridges = analyze_bridges(paragraphs)
    report: dict = {
        "tool": "written-rigor-zh flow_check.py",
        "version": VERSION,
        "input": str(path),
        "summary": basic_stats(paragraphs),
        "connectors": analyze_connectors(sentences),
        "bridges": bridges,
        "bridge_review_count": sum(1 for item in bridges if item["status"] == "需人工确认"),
        "references": analyze_references(paragraphs),
        "openings": analyze_openings(path),
        "paragraph_conclusions": [
            {
                "location": paragraph.location,
                "conclusion": (split_sentences(paragraph.text) or [paragraph.text])[-1],
            }
            for paragraph in paragraphs
            if is_prose_paragraph(paragraph)
        ],
    }
    if before:
        report["baseline"] = compare_before(before, paragraphs)
    if outline:
        report["outline"] = compare_outline(paragraphs, outline)
    return report


def render_markdown(report: dict) -> str:
    summary = report["summary"]
    lines = [
        "# 衔接与压缩复核",
        "",
        f"- 工具版本：`{report['version']}`",
        f"- 文件：`{report['input']}`",
        f"- 正文段落 {summary['paragraphs']} 段，句子 {summary['sentences']} 句，汉字 {summary['characters']} 字。",
        f"- 平均句长 {summary['average_sentence_characters']} 字；10 字以内短句 {summary['short_sentences_le_10']} 句；45 字以上长句 {summary['long_sentences_ge_45']} 句。",
        f"- 逗号 {summary['commas']} 个，分号 {summary['semicolons']} 个，“一 + 量词” {summary['one_measure_words']} 处。",
        "",
        "> 本报告只列连接词、字面重合、回指和压缩变化，推理是否成立仍须结合原件判断。",
        "",
        "## 一、连接词分布",
        "",
    ]
    connector_data = report["connectors"]
    nonzero_categories = [
        category
        for category in CATEGORY_ORDER
        if connector_data["categories"].get(category)
    ]
    if nonzero_categories:
        lines.extend(["| 关系 | 次数 | 词项 |", "| --- | ---: | --- |"])
        for category in nonzero_categories:
            terms = [
                f"{name}×{count}"
                for name, count in connector_data["counts"].items()
                if count and dict((n, c) for n, c, _ in CONNECTORS)[name] == category
            ]
            lines.append(
                f"| {category} | {connector_data['categories'][category]} | {'、'.join(terms)} |"
            )
    else:
        lines.append("正文未出现词表中的显性连接词。")
    if connector_data["repeated_starters"]:
        lines.append("")
        lines.append(
            "句首重复提示："
            + "；".join(
                f"“{item['connector']}”起句 {item['count']} 次"
                for item in connector_data["repeated_starters"]
            )
            + "。检查是否需要用因果、条件或事项关系改写成不同结构。"
        )
    if connector_data["adjacent_same_starters"]:
        lines.append("")
        lines.append(
            f"相邻两句使用同一起句连接词 {len(connector_data['adjacent_same_starters'])} 处，建议回读是否机械分段。"
        )

    lines.extend(["", "## 二、段落承接", ""])
    bridges = report["bridges"]
    if not bridges:
        lines.append("没有可比较的相邻正文段落。")
    else:
        lines.append(
            f"相邻正文段落 {len(bridges)} 处，其中无显性字面衔接 {report['bridge_review_count']} 处。"
        )
        lines.append("")
        for index, item in enumerate(bridges[:MAX_SHOW], 1):
            lines.append(
                f"{index}. **{item['from']} → {item['to']}**（{item['status']}）"
            )
            lines.append(f"   - 上段结论：{item['closing']}")
            lines.append(f"   - 下段开头：{item['opening']}")
            if item["shared_terms"]:
                lines.append(f"   - 共同词：{'、'.join(item['shared_terms'])}")
            if item["explicit_starter"]:
                lines.append(f"   - 显性连接：{item['explicit_starter']}")
        if len(bridges) > MAX_SHOW:
            lines.append(f"\n另有 {len(bridges) - MAX_SHOW} 处未列出。")

    references = report["references"]
    lines.extend(["", "## 三、回指和省略提示", ""])
    if references:
        lines.append(
            f"发现 {len(references)} 句在分句开头使用回指或范围词，逐句核对先行对象是否唯一。"
        )
        for item in references[:6]:
            lines.append(f"- {item['location']}：{item['sentence']}")
        if len(references) > 6:
            lines.append(f"- 另有 {len(references) - 6} 句。")
    else:
        lines.append("未发现词表中的分句开头回指词。")

    openings = report.get("openings", {})
    lines.extend(["", "## 四、开头模板复检", ""])
    lines.append(
        f"共读取 {openings.get('sentence_count', 0)} 个正文句。"
        "下列开头在至少 3 句重复出现，逐处检查是否逐页套用同一句外壳："
    )
    navigation = openings.get("navigation_openers", [])
    long_repeats = openings.get("repeated_long_openers", [])
    if navigation:
        lines.extend(["", "| 导航式开头 | 次数 | 示例 |", "| --- | ---: | --- |"])
        for item in navigation:
            example = item["examples"][0]["opening"] if item["examples"] else ""
            lines.append(f"| {item['prefix']} | {item['count']} | {example[:60]} |")
    if long_repeats:
        lines.extend(["", "| 重复长开头（前 8 字） | 次数 | 示例 |", "| --- | ---: | --- |"])
        for item in long_repeats:
            example = item["examples"][0]["opening"] if item["examples"] else ""
            lines.append(f"| {item['prefix']} | {item['count']} | {example[:60]} |")
    if not navigation and not long_repeats:
        lines.append("未发现 3 次以上重复的导航式开头或长开头。重复结构仍须人工通读确认。")

    if "baseline" in report:
        baseline = report["baseline"]
        lines.extend(["", "## 五、与原稿对照", ""])
        before = baseline["before_stats"]
        after = baseline["after_stats"]
        lines.append(
            f"对齐修改句 {baseline['changed_sentence_pairs']} 对；"
            f"平均句长 {before['average_sentence_characters']} → {after['average_sentence_characters']} 字；"
            f"“一 + 量词” {before['one_measure_words']} → {after['one_measure_words']} 处。"
        )
        lines.append(
            f"有 {baseline['removed_one_measure_word_count']} 处一量词被删，"
            f"{baseline['comma_drop_pair_count']} 句逗号减少。逐处确认是否影响数量、节奏或条件。"
        )
        if baseline["removed_one_measure_words"]:
            lines.append("")
            lines.append("**一量词减少的句子（人工确认）**")
            for item in baseline["removed_one_measure_words"]:
                lines.append(f"- 删去：{'、'.join(item['removed'])}")
                lines.append(f"  - 前：{item['before']}")
                lines.append(f"  - 后：{item['after']}")
        changes = baseline["connector_changes"]
        if changes:
            lines.append("")
            lines.append("**连接词数量变化（人工确认）**")
            lines.append("| 关系 | 原稿 | 改稿 |")
            lines.append("| --- | ---: | ---: |")
            for category in CATEGORY_ORDER:
                if category in changes:
                    item = changes[category]
                    lines.append(f"| {category} | {item['before']} | {item['after']} |")
        else:
            lines.append("")
            lines.append("连接词类别数量未变化。")

    if "outline" in report:
        outline = report["outline"]
        lines.extend(["", "## 六、主旨提纲对照", ""])
        lines.append(f"- 一句话主张：{outline['claim'] or '未填写'}")
        if outline.get("chain"):
            lines.append("- 因果链：" + "；".join(outline["chain"]))
        if outline.get("opening_overlap") is not None:
            lines.append(
                f"- 开头与主张共同词：{'、'.join(outline['opening_overlap']) or '无'}"
            )
            lines.append(
                f"- 结尾与主张共同词：{'、'.join(outline['closing_overlap']) or '无'}"
            )
        if outline["paragraphs"]:
            lines.append("")
            for item in outline["paragraphs"]:
                step = f"第 {item['case_step']} 步" if item["case_step"] else "未对应"
                lines.append(
                    f"- {item['location']} → {step}"
                    + (
                        f"（共同词：{'、'.join(item['shared_terms'])}）"
                        if item["shared_terms"]
                        else ""
                    )
                )
        else:
            lines.append("- 提纲没有可读取的因果链条目。")

    lines.append("")
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="检查段落承接、连接词分布和压缩前后变化。"
    )
    parser.add_argument("path", type=Path, help="待检查的 TXT、Markdown 或 DOCX 文件。")
    parser.add_argument("--before", type=Path, help="改稿前的版本，用于比较压缩变化。")
    parser.add_argument("--outline", type=Path, help="主旨与承接提纲。")
    parser.add_argument(
        "--format",
        choices=("md", "json"),
        default="md",
        help="输出格式，默认 md。",
    )
    parser.add_argument("--output", type=Path, help="将报告写入指定文件。")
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
    inputs = [args.path]
    if args.before:
        inputs.append(args.before)
    if args.outline:
        inputs.append(args.outline)
    missing = [str(item) for item in inputs if not item.is_file()]
    if missing:
        print("文件不存在：" + "；".join(missing), file=sys.stderr)
        return 2
    if args.output:
        output = args.output.resolve()
        if any(output == item.resolve() for item in inputs):
            print("报告不能覆盖输入文件。", file=sys.stderr)
            return 2
    try:
        report = analyze(args.path, args.before, args.outline)
    except (OSError, ValueError, KeyError, BadZipFile, ET.ParseError) as exc:
        print(f"无法完成分析：{exc}", file=sys.stderr)
        return 2
    rendered = (
        json.dumps(report, ensure_ascii=False, indent=2)
        if args.format == "json"
        else render_markdown(report)
    )
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
