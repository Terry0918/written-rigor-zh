"""Tests for personal_corpus.py. All examples are fictitious."""

from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "personal_corpus.py"
LOG = ROOT / "scripts" / "log_expression.py"


class PersonalCorpus(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.home = self.work / "personal"

    def run_cli(self, *args, expect=0, env=None):
        run = subprocess.run(
            [sys.executable, "-B", str(CLI), *args],
            cwd=self.work,
            encoding="utf-8",
            capture_output=True,
            env=env,
        )
        self.assertEqual(run.returncode, expect, run.stderr + run.stdout[:800])
        return run

    def write(self, relative, text):
        path = self.work / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def seed_library(self):
        self.write(
            "personal/corpus/a.md",
            "# 年度合规复核\n\n"
            "项目组先核对订单与配置，因此项目组确定核查范围。"
            "项目组应当逐项核对服务记录，并留存确认材料。\n\n"
            "现有材料尚不足以认定对方未履行付款义务。\n\n"
            "项目组应当逐项核对费用清单。\n\n"
            "旧稿里还写着项目收口后提交材料。\n",
        )
        self.write(
            "personal/corpus/b.txt",
            "客户确认后，项目组应当逐项核对交付范围，并提交书面意见。\n\n"
            "综上，项目组按确认范围开展核查。\n",
        )
        self.write(
            "personal/databases/prefs.md",
            "# 我的词库\n\n"
            "## 常用表述\n"
            "- 逐项核对｜用于核查事项\n"
            "- 现函告如下｜函件开头\n\n"
            "## 回避表述\n"
            "- 收口\n"
            "- 搞定\n\n"
            "## 术语\n"
            "- 数据处理者｜按现行法定义使用\n\n"
            "## 连接与承接\n"
            "- 据此\n\n"
            "## 例句\n"
            "- 现有材料尚不足以认定对方未履行付款义务。\n",
        )

    def test_init_creates_layout_and_templates(self):
        self.run_cli("init", "--home", str(self.home))
        self.assertTrue((self.home / "corpus").is_dir())
        self.assertTrue((self.home / "databases").is_dir())
        guide = self.home / "使用说明.md"
        self.assertTrue(guide.exists())
        self.assertIn("personal_corpus.py sync", guide.read_text(encoding="utf-8"))
        template = self.home / "词库模板.md"
        self.assertTrue(template.exists())
        self.assertIn("回避表述", template.read_text(encoding="utf-8"))

    def test_sync_builds_profile_from_corpus_and_databases(self):
        self.seed_library()
        self.write(
            "personal/databases/rules.json",
            json.dumps(
                {
                    "avoid": ["形成闭环"],
                    "terms": [{"text": "个人信息", "note": "法律术语"}],
                    "preferred": {"留存备查": "档案用语"},
                },
                ensure_ascii=False,
            ),
        )
        self.write(
            "personal/databases/list.csv",
            "类别,文本,说明\n"
            "常用表述,兹就有关事项函告如下,函件开头\n"
            "回避表述,落地,\n"
            "术语,数据出境,合规术语\n",
        )
        self.write(
            "personal/databases/table.md",
            "| 表述 | 说明 |\n| --- | --- |\n| 据此办理 | 承接前项 |\n",
        )
        self.write("personal/databases/README.md", "## 回避表述\n- 不应被读取\n")
        self.write("personal/corpus/broken.docx", "not a zip archive")
        pdf = self.write("extra/notes.pdf", "placeholder")

        run = self.run_cli(
            "sync",
            "--home",
            str(self.home),
            "--corpus",
            str(pdf),
            "--json",
        )
        report = json.loads(run.stdout)
        self.assertEqual(report["version"], "1.9.0")
        self.assertEqual(Path(report["home"]), self.home.resolve())
        self.assertEqual(report["corpus_stats"]["files"], 2)
        self.assertGreaterEqual(report["corpus_stats"]["sentences"], 6)
        self.assertIn("本人文稿较少", report["corpus_warning"])

        statuses = {row["name"]: row["status"] for row in report["corpus_files"]}
        self.assertEqual(statuses["a.md"], "ok")
        self.assertEqual(statuses["b.txt"], "ok")
        self.assertEqual(statuses["broken.docx"], "error")
        warning_text = "\n".join(report["warnings"])
        self.assertIn("无法读取文稿", warning_text)
        self.assertIn("未支持的格式", warning_text)
        self.assertIn("notes.pdf", warning_text)

        categories = report["categories"]
        self.assertEqual(report["category_counts"]["preferred"], 5)
        self.assertEqual(report["category_counts"]["avoid"], 4)
        self.assertEqual(report["category_counts"]["terms"], 3)
        self.assertEqual(report["category_counts"]["connectors"], 1)
        self.assertEqual(report["category_counts"]["examples"], 1)
        preferred = {entry["text"] for entry in categories["preferred"]}
        self.assertIn("逐项核对", preferred)
        self.assertIn("留存备查", preferred)
        self.assertIn("据此办理", preferred)
        self.assertIn("兹就有关事项函告如下", preferred)
        avoid = {entry["text"] for entry in categories["avoid"]}
        self.assertIn("收口", avoid)
        self.assertIn("形成闭环", avoid)
        self.assertIn("落地", avoid)
        self.assertNotIn("不应被读取", avoid)

        self.assertTrue(any("逐项核对" in row["text"] for row in report["top_phrases"]))
        connector_names = {row["name"] for row in report["connectors"]}
        self.assertIn("因此", connector_names)
        self.assertIn("综上", connector_names)
        self.assertEqual(report["avoid_hits"][0]["text"], "收口")
        self.assertEqual(report["avoid_hits"][0]["count"], 1)
        self.assertTrue(report["samples"])
        self.assertTrue(all("收口" not in row["text"] for row in report["samples"]))

        profile = (self.home / "style-profile.md").read_text(encoding="utf-8")
        self.assertIn("个人文风档案", profile)
        self.assertIn("逐项核对", profile)
        self.assertIn("数据处理者", profile)
        self.assertIn("收口", profile)
        samples = (self.home / "voice-samples.md").read_text(encoding="utf-8")
        self.assertIn("本人文稿句例", samples)
        self.assertTrue((self.home / "corpus-index.json").exists())

        again = json.loads(
            self.run_cli("sync", "--home", str(self.home), "--json").stdout
        )
        self.assertEqual(again["category_counts"], report["category_counts"])
        self.assertEqual(again["corpus_stats"], report["corpus_stats"])
        self.assertEqual(
            len({entry["text"] for entry in again["categories"]["preferred"]}),
            len(again["categories"]["preferred"]),
        )

    def test_docx_corpus_and_extra_corpus_path(self):
        self.home.mkdir(parents=True)
        self.write(
            "personal/corpus/sample.docx",
            "",
        )
        docx = self.home / "corpus" / "sample.docx"
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body><w:p><w:r><w:t>项目组应当逐项核对服务记录，并提交书面意见。</w:t></w:r></w:p></w:body></w:document>"
        )
        with ZipFile(docx, "w") as archive:
            archive.writestr("word/document.xml", xml)
        self.write(
            "elsewhere/old.txt",
            "客户确认后，项目组提交核查范围。\n",
        )
        report = json.loads(
            self.run_cli(
                "sync",
                "--home",
                str(self.home),
                "--corpus",
                str(self.work / "elsewhere" / "old.txt"),
                "--json",
            ).stdout
        )
        self.assertEqual(report["corpus_stats"]["files"], 2)
        self.assertGreaterEqual(report["corpus_stats"]["sentences"], 2)
        names = {row["name"] for row in report["corpus_files"]}
        self.assertIn("sample.docx", names)
        self.assertIn("old.txt", names)

    def test_check_uses_personal_avoid_terms(self):
        self.write(
            "personal/databases/db.md",
            "## 回避表述\n- 收口\n- 搞定\n\n## 常用表述\n- 逐项核对\n",
        )
        bad = self.write("draft.md", "项目组完成核查后收口，并提交材料。\n")
        good = self.write("clean.md", "项目组完成核查后提交材料，并逐项核对。\n")

        run = self.run_cli("check", str(bad), "--home", str(self.home), "--json", expect=1)
        report = json.loads(run.stdout)
        self.assertEqual(report["summary"]["hits"], 1)
        self.assertEqual(report["avoid_hits"][0]["term"], "收口")
        self.assertIn("收口", report["avoid_hits"][0]["excerpt"])
        self.assertEqual(report["preferred_usage"], [])

        clean = self.run_cli("check", str(good), "--home", str(self.home), "--json")
        clean_report = json.loads(clean.stdout)
        self.assertEqual(clean_report["summary"]["hits"], 0)
        self.assertEqual(clean_report["preferred_usage"], [{"text": "逐项核对", "count": 1}])

        never = self.run_cli(
            "check", str(bad), "--home", str(self.home), "--json", "--never-fail"
        )
        self.assertEqual(json.loads(never.stdout)["summary"]["hits"], 1)
        self.run_cli(
            "check", str(self.work / "missing.md"), "--home", str(self.home), expect=2
        )

    def test_status_and_search(self):
        self.seed_library()
        self.run_cli("sync", "--home", str(self.home))
        status = json.loads(
            self.run_cli("status", "--home", str(self.home), "--json").stdout
        )
        self.assertTrue(status["exists"])
        self.assertEqual(status["corpus_files"], 2)
        self.assertEqual(status["database_files"], 1)
        self.assertTrue(status["profile"])
        self.assertTrue(status["voice_samples"])
        self.assertGreater(status["samples"], 0)
        self.assertEqual(status["corpus_stats"]["files"], 2)

        found = json.loads(
            self.run_cli(
                "search", "逐项核对", "--home", str(self.home), "--json"
            ).stdout
        )
        types = {row["type"] for row in found["matches"]}
        self.assertIn("文稿", types)
        self.assertIn("词库·常用表述", types)

        none = json.loads(
            self.run_cli(
                "search", "完全不存在的内容", "--home", str(self.home), "--json"
            ).stdout
        )
        self.assertEqual(none["matches"], [])

    def test_env_home_and_log_expression_integration(self):
        self.write(
            "personal/corpus/a.md",
            "项目组核对材料后提交书面意见，并留存确认记录。\n",
        )
        env = os.environ.copy()
        env["WRITTEN_RIGOR_HOME"] = str(self.home)
        recorded = subprocess.run(
            [
                sys.executable,
                "-B",
                str(LOG),
                "--orig",
                "项目组核对材料。提交意见。",
                "--revised",
                "项目组核对材料后提交书面意见。",
                "--category",
                "句间承接",
                "--reason",
                "合并为条件与动作。",
                "--source",
                "自拟测试",
            ],
            cwd=self.work,
            encoding="utf-8",
            capture_output=True,
            env=env,
        )
        self.assertEqual(recorded.returncode, 0, recorded.stderr)
        library = self.home / "expression-library.local.md"
        self.assertTrue(library.exists())
        self.assertIn("项目组核对材料后提交书面意见。", library.read_text(encoding="utf-8"))

        report = json.loads(self.run_cli("sync", "--json", env=env).stdout)
        self.assertEqual(Path(report["home"]), self.home.resolve())
        self.assertEqual(report["expression_library"]["count"], 1)
        self.assertIn(
            "项目组核对材料后提交书面意见。",
            (self.home / "style-profile.md").read_text(encoding="utf-8"),
        )
        status = json.loads(self.run_cli("status", "--json", env=env).stdout)
        self.assertEqual(Path(status["home"]), self.home.resolve())

    def test_empty_library_and_unsynced_status(self):
        missing = json.loads(
            self.run_cli("status", "--home", str(self.work / "absent"), "--json").stdout
        )
        self.assertFalse(missing["exists"])

        self.run_cli("init", "--home", str(self.home))
        report = json.loads(
            self.run_cli("sync", "--home", str(self.home), "--json").stdout
        )
        self.assertEqual(report["corpus_stats"]["files"], 0)
        self.assertEqual(report["corpus_stats"]["sentences"], 0)
        self.assertIn("暂无本人文稿", report["corpus_warning"])
        profile = (self.home / "style-profile.md").read_text(encoding="utf-8")
        self.assertIn("暂无本人文稿", profile)
        samples = (self.home / "voice-samples.md").read_text(encoding="utf-8")
        self.assertIn("暂无可用句例", samples)


if __name__ == "__main__":
    unittest.main()
