"""Tests for flow_check.py and log_expression.py. All examples are fictitious."""

from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT / "scripts" / "flow_check.py"
LOG = ROOT / "scripts" / "log_expression.py"


class FlowAndExpression(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)

    def write(self, name, text):
        path = self.work / name
        path.write_text(text, encoding="utf-8")
        return path

    def flow(self, *args):
        run = subprocess.run(
            [sys.executable, "-B", str(FLOW), *args, "--format", "json"],
            cwd=self.work,
            encoding="utf-8",
            capture_output=True,
        )
        self.assertEqual(run.returncode, 0, run.stderr + run.stdout[:500])
        return json.loads(run.stdout)

    def test_connectors_bridges_and_references(self):
        path = self.write(
            "draft.txt",
            "项目组先核对订单与配置。因此，项目组提交核查范围。\n\n"
            "因此，项目组按确认范围开展工作。上述材料由客户确认。\n",
        )
        report = self.flow(str(path))
        self.assertEqual(report["version"], "1.9.0")
        self.assertEqual(report["connectors"]["counts"]["因此"], 2)
        self.assertEqual(report["connectors"]["categories"]["结果"], 2)
        self.assertTrue(report["connectors"]["adjacent_same_starters"])
        self.assertEqual(len(report["bridges"]), 1)
        self.assertEqual(report["bridges"][0]["status"], "有共同词")
        self.assertTrue(report["references"])

    def test_baseline_reports_over_compression(self):
        old = self.write("old.txt", "因为材料不齐，请补交一份清单，并由项目组核对。\n")
        new = self.write("new.txt", "材料不齐的，请补交清单并由项目组核对。\n")
        report = self.flow(str(new), "--before", str(old))
        baseline = report["baseline"]
        self.assertEqual(baseline["removed_one_measure_word_count"], 1)
        self.assertIn("一份", baseline["removed_one_measure_words"][0]["removed"])
        self.assertEqual(baseline["connector_changes"]["原因"], {"before": 1, "after": 0})
        self.assertGreaterEqual(baseline["comma_drop_pair_count"], 1)

    def test_outline_mapping(self):
        outline = self.write(
            "outline.md",
            "# 提纲\n\n## 一句话主张\n项目组应先核对订单与配置。\n\n"
            "## 因果链\n1. 核对订单与配置是确定范围的前提。\n"
            "2. 确认范围后按步骤开展核查。\n",
        )
        text = self.write(
            "body.txt",
            "项目组先核对订单与配置，再确定核查范围。\n\n"
            "客户确认后，项目组按确认范围开展核查。\n",
        )
        report = self.flow(str(text), "--outline", str(outline))
        outline_report = report["outline"]
        self.assertEqual(outline_report["claim"], "项目组应先核对订单与配置。")
        self.assertEqual([item["case_step"] for item in outline_report["paragraphs"]], [1, 2])

    def test_docx_skips_table_cells(self):
        path = self.work / "sample.docx"
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body>"
            "<w:p><w:r><w:t>项目组先核对订单与配置。因此，项目组确定核查范围。</w:t></w:r></w:p>"
            "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>表内文字不应参与段落分析。</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
            "<w:p><w:r><w:t>客户确认后，项目组按确认范围开展核查。</w:t></w:r></w:p>"
            "</w:body></w:document>"
        )
        with ZipFile(path, "w") as archive:
            archive.writestr("word/document.xml", xml)
        report = self.flow(str(path))
        self.assertEqual(report["summary"]["paragraphs"], 2)
        self.assertNotIn("表内文字", json.dumps(report, ensure_ascii=False))

    def test_repeated_navigation_openings_are_reported(self):
        path = self.write(
            "script.md",
            "## 第一节\n\n这一页讲三组界限和两项政策。\n\n"
            "## 第二节\n\n这一页把三类角色放在一张表上。\n\n"
            "## 第三节\n\n这一页列出四个审查点。\n\n"
            "## 第四节\n\n审查从取证合法性开始。\n",
        )
        report = self.flow(str(path))
        navigation = {item["prefix"]: item["count"] for item in report["openings"]["navigation_openers"]}
        self.assertEqual(navigation.get("这一页"), 3)
        self.assertEqual(report["openings"]["repeated_long_openers"], [])

    def test_expression_library_log_and_stats(self):
        library = self.work / "expression-library.local.md"
        common = [
            sys.executable,
            "-B",
            str(LOG),
            "--library",
            str(library),
        ]
        first = subprocess.run(
            common
            + [
                "--orig",
                "项目组核对材料。因此，提交意见。",
                "--revised",
                "项目组核对材料后提交意见。",
                "--category",
                "句间承接",
                "--issue",
                "连接词空转、句子短促",
                "--reason",
                "合并为条件与动作。",
                "--genre",
                "法律意见",
                "--source",
                "自拟测试",
            ],
            cwd=self.work,
            encoding="utf-8",
            capture_output=True,
        )
        self.assertEqual(first.returncode, 0, first.stderr)
        text = library.read_text(encoding="utf-8")
        self.assertIn("项目组核对材料后提交意见。", text)
        self.assertIn("句间承接", text)
        second = subprocess.run(
            common
            + [
                "--orig",
                "甲|乙",
                "--revised",
                "甲与乙",
                "--category",
                "用词",
                "--reason",
                "处理分隔符。",
            ],
            cwd=self.work,
            encoding="utf-8",
            capture_output=True,
        )
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("甲／乙", library.read_text(encoding="utf-8"))
        stats = subprocess.run(
            common + ["--stats"],
            cwd=self.work,
            encoding="utf-8",
            capture_output=True,
        )
        self.assertEqual(stats.returncode, 0, stats.stderr)
        self.assertIn("共 2 条", stats.stdout)
        self.assertIn("句间承接：1 条", stats.stdout)


if __name__ == "__main__":
    unittest.main()
