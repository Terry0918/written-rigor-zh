"""Checks for the public CLI. All examples are fictitious."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "lint_text.py"


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)

    def scan(self, name, *args, status=0):
        p = subprocess.run([sys.executable, "-B", str(CLI), name, "--format", "json", *args],
                           cwd=self.work, encoding="utf-8", capture_output=True)
        self.assertEqual(p.returncode, status, p.stderr + p.stdout[:600])
        return json.loads(p.stdout)

    def write(self, name, contents):
        (self.work / name).write_text(contents, encoding="utf-8")

    def test_protected_terms(self):
        parts = ["未经同意不得转让。", "未见签收单，尚不足以认定拒收。", "原件、附件、回执均已归档。",
                 "服务费按每小时80元计算。", "合同自签订之日起生效。", "风险与应对", "复审与轮次表",
                 "权利与义务", "交付与验收", "卡尔·拉伦茨", "单位为元／小时。", "2025/12/03",
                 "检查交付物与人员的对应关系。", "居住地与工作地之间有直达班车。", "这块钢板厚两厘米。",
                 "请说明应提交什么材料。"]
        self.write("clean.txt", "\n".join(parts))
        self.assertEqual(self.scan("clean.txt", "--stage", "draft")["findings"], [])

    def test_new_label_and_local_approval(self):
        self.write("note.html", "<table><tr><th>订单编号</th><th>工时</th></tr></table><button>提交</button>")
        self.write("approved.txt", "订单编号\n")
        result = self.scan("note.html", "--fail-on", "review", status=1)
        self.assertEqual([r["rule"] for r in result["findings"]], ["LABEL_NEW"])
        self.assertFalse(self.scan("note.html", "--allow-labels", "approved.txt")["findings"])
        self.write("bad.csv", "对象与归属,工时\nA,1")
        self.write("approved.txt", "对象与归属")
        self.assertGreater(self.scan("bad.csv", "--allow-labels", "approved.txt",
                                     status=1)["summary"]["severity"]["error"], 0)

    def test_short_labels_and_stages(self):
        self.write("draft.txt", "临时栏名")
        self.assertFalse(self.scan("draft.txt", "--stage", "draft")["findings"])
        self.assertEqual(self.scan("draft.txt")["findings"][0]["severity"], "review")
        self.write("draft.txt", "总体来看，相关部门应尽快报送材料。")
        rows = self.scan("draft.txt", "--stage", "draft", "--fail-on", "warn", status=1)["findings"]
        self.assertTrue({"P10", "P34"} <= {r["rule"] for r in rows})
        self.assertTrue(all(r["track"] == "sentence" for r in rows))

    def test_visible_and_hidden_html(self):
        self.write("page.html", '<script>收口</script><img alt="复映件"><input aria-label="工时">'
                   '<p>请于请于周三提交。</p><style>搞定</style><code>搞定</code>')
        rules = {r["rule"] for r in self.scan("page.html", status=1)["findings"]}
        self.assertEqual(rules, {"P28", "P31"})

    def test_broken_partial_empty_and_unknown(self):
        with ZipFile(self.work / "partial.docx", "w") as z:
            z.writestr("word/document.xml", "<x><p><t>文字</t></p></x>")
            z.writestr("word/header1.xml", "<broken")
        for path in ("broken.xlsx", "empty.html", "unknown.pdf"):
            self.write(path, "" if path.endswith("html") else "x")
        self.assertEqual(self.scan(".", "--strict-coverage", status=2)["summary"]["unsupported_files"], 4)

    def test_source_preserved(self):
        self.write("note.txt", "原稿")
        result = subprocess.run([sys.executable, str(CLI), "note.txt", "--output", "note.txt"],
                                cwd=self.work, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual((self.work / "note.txt").read_text(encoding="utf-8"), "原稿")

    def test_archive_headers(self):
        with ZipFile(self.work / "sheet.xlsx", "w") as z:
            z.writestr("xl/worksheets/sheet1.xml",
                       '<worksheet><c r="A1" t="inlineStr"><is><t>内部栏名</t></is></c>'
                       '<c r="A2" t="inlineStr"><is><t>样品</t></is></c></worksheet>')
        rows = self.scan("sheet.xlsx", "--labels", "headers")["findings"]
        self.assertEqual([r["excerpt"] for r in rows], ["内部栏名"])

    def test_comments_both_excel_paths(self):
        for part in ("xl/comments/comment1.xml", "xl/comments1.xml"):
            with self.subTest(part=part):
                with ZipFile(self.work / "sample.xlsx", "w") as z:
                    z.writestr("xl/worksheets/sheet1.xml",
                               '<worksheet><c r="A1" t="inlineStr"><is><t>工时</t></is></c></worksheet>')
                    z.writestr(part, '<comments><commentList><comment ref="A2"><text>'
                                    '<t>请提交复映件。</t></text></comment></commentList></comments>')
                rows = self.scan("sample.xlsx", "--strict-coverage", status=1)["findings"]
                self.assertEqual([r["rule"] for r in rows], ["P28"])
                self.assertIn("A2", rows[0]["location"])

    def test_compound_sentence_and_building_term(self):
        self.write("text.txt", "请检查门窗收口处是否开裂。\n本次讨论结束。交付物与人。")
        rows = self.scan("text.txt", "--stage", "draft", status=1)["findings"]
        self.assertEqual([r["rule"] for r in rows], ["WR004_YU_HARD_LABEL"])
        self.assertIn("交付物与人", rows[0]["excerpt"])

    def test_reverse_prohibition(self):
        self.write("old.txt", "未经书面授权，不得向外部发送。")
        self.write("new.txt", "未经书面授权，可以向外部发送。")
        result = self.scan("new.txt", "--baseline", "old.txt", "--fail-on", "review", status=1)
        self.assertIn("LIMIT_CHANGE", {r["rule"] for r in result["findings"]})

    def test_only_repetition_is_flagged_for_reduction(self):
        self.write("long.txt", "请整理合同、发票、送货单、签收单、验收单等交易凭证。")
        self.assertEqual(self.scan("long.txt", "--fail-on", "warn")["findings"], [])
        self.write("stacked.txt", "各部门要全面、深入、细致、扎实地开展自查。")
        rows = self.scan("stacked.txt", "--fail-on", "warn")["findings"]
        self.assertEqual([(r["rule"], r["severity"]) for r in rows], [("P39", "review")])
        self.assertEqual(self.scan("stacked.txt", "--fail-on", "review", status=1)["findings"][0]["rule"], "P39")
        self.write("closed.txt", "请于 12 月 20 日前提交验收单、签收单、发票及付款凭证。")
        self.assertEqual(self.scan("closed.txt", "--fail-on", "warn")["findings"], [])

    def test_closing_label_must_expand(self):
        self.write("closing.txt", "本课收束\n")
        rows = self.scan("closing.txt", "--stage", "draft", status=1)["findings"]
        self.assertEqual([r["rule"] for r in rows], ["WR002_COLLOQUIAL"])
        self.assertIn("最终目的", rows[0]["suggestion"])
        self.write("closing2.txt", "本节收束\n")
        rows2 = self.scan("closing2.txt", "--stage", "draft", status=1)["findings"]
        self.assertEqual([r["rule"] for r in rows2], ["WR002_COLLOQUIAL"])
        self.assertIn("最终目的", rows2[0]["suggestion"])
        self.write(
            "closing_ok.txt",
            "本节课想要达到的最终目的，是让读者能够读懂合同条款，并能逐项核对合同要件。\n",
        )
        self.assertEqual(self.scan("closing_ok.txt", "--stage", "draft")["findings"], [])

    def test_catalog_and_examples_agree(self):
        catalog = ROOT / "references"
        book = (catalog / "anti-patterns.md").read_text(encoding="utf-8")
        specs = json.loads((catalog / "patterns.json").read_text(encoding="utf-8"))
        for spec in specs:
            self.assertIn(spec["id"] + "　" + spec["name"], book)
            for before, after in spec["pairs"]:
                self.assertIn(f"| {before} | {after} |", book)

    def test_workflow_catalog_and_version_agree(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        workflow = (ROOT / "references" / "workflow.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        lexicon = json.loads((ROOT / "references" / "lexicon.json").read_text(encoding="utf-8"))
        self.assertIn('version: "1.11.0"', skill)
        self.assertEqual(lexicon["version"], "1.11.0")
        self.assertIn("references/workflow.md", readme)
        self.assertIn("```mermaid", workflow)
        self.assertIn("回退条件", workflow)
        self.assertNotIn("五步流程", skill + workflow)
        self.assertIn("references/sentence-craft.md", skill)
        self.assertIn("references/sentence-craft.md", readme)
        self.assertIn("references/flow-and-compression.md", skill)
        self.assertIn("flow-and-compression.md", workflow)
        self.assertIn("references/flow-and-compression.md", readme)
        self.assertIn("references/phrase-bank.json", skill)
        self.assertIn("references/phrase-bank.md", readme)
        self.assertIn("references/style-models.md", skill)
        self.assertIn("templates/argument-outline.md", skill)
        self.assertIn("templates/expression-library.md", skill)
        self.assertIn("scripts/flow_check.py", skill)
        self.assertIn("scripts/log_expression.py", skill)
        self.assertIn("references/personal-corpus.md", skill)
        self.assertIn("references/personal-corpus.md", readme)
        self.assertIn("scripts/personal_corpus.py", skill)
        self.assertIn("scripts/personal_corpus.py", readme)
        self.assertIn("templates/personal-database.md", readme)
        self.assertIn("个人素材库", workflow)
        gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("personal/", gitignore)
        for stage in ("搭架构", "填内容", "首轮去 AI 味", "补全主谓宾定状补",
                      "同义去重与限缩", "加法言法语", "统一公文格式", "交付前终检"):
            self.assertIn(stage, skill)
            self.assertIn(stage, workflow)
        self.assertIn("初稿回读", skill)
        self.assertIn("初稿回读", workflow)
        self.assertIn("原意还原与重构扩写", skill)
        self.assertIn("原意还原与重构扩写", workflow)
        self.assertIn("templates/meaning-card.md", skill)
        self.assertIn("references/meaning-reconstruction.md", skill)
        self.assertIn("references/meaning-reconstruction.md", readme)

    def test_meaning_reconstruction_is_a_gate_before_style(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        workflow = (ROOT / "references" / "workflow.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        guide = (ROOT / "references" / "meaning-reconstruction.md").read_text(encoding="utf-8")
        card = (ROOT / "templates" / "meaning-card.md").read_text(encoding="utf-8")
        self.assertLess(skill.index("### 2b. 原意还原与重构扩写"), skill.index("## 三、首轮去 AI 味"))
        self.assertLess(workflow.index("S2B["), workflow.index("S3["))
        self.assertLess(readme.index("2b. **原意还原与重构扩写**"), readme.index("3. **首轮去 AI 味**"))
        for phrase in ("谁在说话", "回到来源", "重构扩写", "语义回核", "待核", "不能顺着原句"):
            self.assertIn(phrase, guide)
        for field in ("原意还原", "来源和证据", "重构扩写", "必须保留", "语义回核"):
            self.assertIn(field, card)

    def test_completeness_precedes_concision(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        workflow = (ROOT / "references" / "workflow.md").read_text(encoding="utf-8")
        writing = (ROOT / "references" / "writing-standard.md").read_text(encoding="utf-8")
        guide = (ROOT / "references" / "flow-and-compression.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for text in (skill, workflow, writing, guide, readme):
            self.assertIn("只有表达同一个意思", text)
            self.assertNotIn("两个词已能说明八成至九成", text)
            self.assertNotIn("一个词能准确涵盖八成以上范围", text)
        self.assertIn("不同事实、不同条件、不同对象、不同动作、不同理由、不同证据和不同法律后果", skill)
        self.assertIn("不得用“一个词涵盖八成”", skill)
        self.assertIn("拆成", skill)
        anti = (ROOT / "references" / "anti-patterns.md").read_text(encoding="utf-8")
        self.assertIn("### P39　同义修饰堆叠", anti)
        self.assertIn("不同事项的列举不据此判为冗余", anti)

    def test_sentence_craft_and_sources_agree(self):
        craft = (ROOT / "references" / "sentence-craft.md").read_text(encoding="utf-8")
        sources = (ROOT / "references" / "sources.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for term in ("动词配价", "话题和主语", "主干", "朗读", "长定语", "句间"):
            self.assertIn(term, craft)
        for project in ("KKKKhazix/khazix-skills", "KKKKhazix/human-writing"):
            self.assertIn(project, sources)
            self.assertIn(project, readme)
        for project in ("syydaniel/renwei",):
            self.assertIn(project, sources)
            self.assertIn(project, readme)
        self.assertIn("MIT", sources)
        self.assertIn("口播稿", sources)
        for local_path in ("D:/", "D:\\", "G:/", "C:\\Users"):
            self.assertNotIn(local_path, craft + readme + sources)
        for public_doc in (
            ROOT / "SKILL.md",
            ROOT / "README.md",
            ROOT / "STANDARD.md",
            ROOT / "references" / "workflow.md",
            ROOT / "references" / "writing-standard.md",
            ROOT / "references" / "flow-and-compression.md",
            ROOT / "references" / "meaning-reconstruction.md",
            ROOT / "references" / "style-models.md",
            ROOT / "references" / "phrase-bank.md",
            ROOT / "references" / "phrase-bank.json",
            ROOT / "templates" / "argument-outline.md",
            ROOT / "templates" / "expression-library.md",
            ROOT / "templates" / "personal-database.md",
            ROOT / "templates" / "meaning-card.md",
            ROOT / "references" / "personal-corpus.md",
            ROOT / "references" / "compact-prompt.md",
        ):
            text = public_doc.read_text(encoding="utf-8")
            for local_path in ("D:/", "D:\\", "G:/", "C:\\Users"):
                self.assertNotIn(local_path, text, str(public_doc))

    def test_phrase_bank_structure(self):
        bank = json.loads((ROOT / "references" / "phrase-bank.json").read_text(encoding="utf-8"))
        self.assertEqual(bank["version"], "1.11.0")
        self.assertEqual(len(bank["families"]), 18)
        members = [member for family in bank["families"] for member in family["members"]]
        self.assertGreaterEqual(len(members), 100)
        self.assertEqual(len({member["id"] for member in members}), len(members))
        for family in bank["families"]:
            self.assertTrue(family["function"])
            self.assertTrue(family["when"])
            self.assertTrue(family["boundary"])
            self.assertGreaterEqual(len(family["members"]), 4)
            for member in family["members"]:
                self.assertIn(member["density"], (30, 50, 70))
                self.assertTrue(member["registers"])
                for register in member["registers"]:
                    self.assertIn(register, {"通用", "公文", "合同", "法律意见", "学理"})


if __name__ == "__main__":
    unittest.main()
