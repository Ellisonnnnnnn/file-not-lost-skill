from datetime import datetime
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / "skill/file-not-lost"


class Naming(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.config = self.root / ".file-map/config.json"
        self.init()

    def init(self):
        self.call(SKILL / "scripts/sync_map.py", "init", ".", "--name", "技能中心", "--no-previews")

    def call(self, *args, fail=False):
        r = subprocess.run([sys.executable, *args], cwd=self.root, text=True, capture_output=True)
        self.assertEqual(r.returncode != 0, fail, r.stderr)
        return r.stdout.strip()

    def name(self, *args, fail=False):
        return self.call(".file-map/scripts/file_naming.py", "--type", *args, fail=fail)

    def write(self, *args):
        p = self.root / self.name(*args)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("x") as f:
            f.write("<p>稿件</p>")
        return p

    def sync(self):
        self.call(".file-map/scripts/sync_map.py", "sync", ".", "--quiet")
        return json.loads((self.root / "map.json").read_text())["sections"]

    def configure(self, **changes):
        cfg = json.loads(self.config.read_text())
        cfg["naming"].update(changes)
        self.config.write_text(json.dumps(cfg))

    def test_archive(self):
        today = datetime.now().strftime("%Y%m%d")
        self.assertEqual(self.name("设计主稿", "--name", "设计主稿"), f"技能中心-设计主稿-{today}-v1.0.html")
        legacy = self.root / "原型输入.html"
        legacy.write_text("原件")
        old = self.root / "技能中心-设计主稿-20200101-v1.0.html"
        old.write_text("v1")
        self.assertEqual(self.name("设计主稿", "--current"), old.name)
        self.name("设计主稿",fail=True)
        self.name("设计主稿","--version","v1.0.0",fail=True)
        for level, version in [("patch","1.0.1"),("minor","1.1"),("major","2.0")]:
            self.assertTrue(self.write("设计主稿","--archive",level).name.endswith(f"-v{version}.html"))
        snapshot = self.write("设计主稿","--snapshot")
        self.assertRegex(snapshot.as_posix(),r"迭代快照/.+-v2\.0-\d{6}\.html$")
        self.assertEqual([v["v"] for v in self.sync()[0]["item"]["versions"]],["v2.0","v1.1","v1.0.1","v1.0"])
        self.assertEqual(old.read_text(),"v1")
        self.assertEqual(legacy.read_text(),"原件")

    def test_legacy(self):
        original = self.root / "技能中心-设计主稿-v1.0.html"
        original.write_text("原件")
        self.name("设计主稿", fail=True)
        self.name("设计主稿", "--version", "v1.0.0", fail=True)
        latest = self.write("设计主稿", "--version", "v1.1")
        self.assertEqual(self.name("设计主稿", "--current"), latest.name)
        self.assertEqual(original.read_text(), "原件")

    def test_variants(self):
        args = ("优化方案","--name","首页布局","--variant")
        self.write(*args,"A")
        self.write(*args,"B","--dir","设计")
        self.assertEqual(self.write(*args,"B","--archive","minor").parent.name,"设计")
        self.write("方案对比","--name","首页布局","--version","v3.2")
        cards = self.sync()[1]["items"]
        self.assertEqual(len(cards),3)
        self.assertEqual([v["v"] for c in cards if c["name"].endswith("方案B") for v in c["versions"]],["v1.1","v1.0"])

    def test_options(self):
        self.configure(pattern="{date}-{project}-{name}-{type}-{version}", separator="_",
                       project="产品原型组", dateFormat="YYYY-MM-DD",versionFormat="v0.1")
        self.assertRegex(self.write("设计主稿").name,r"^\d{4}-\d\d-\d\d_产品原型组_设计主稿_v0\.1.html$")
        self.write("设计主稿","--archive","patch")
        self.assertEqual(len(self.sync()[0]["item"]["versions"]),2)
        self.assertTrue(self.name("产品需求").endswith(".md"))
        self.name("方案","--dir","../外部",fail=True)
        self.name("方案","--name","../外部",fail=True)
        self.name("方案","--ext","js",fail=True)
        self.configure(enabled=False)
        self.init()
        self.name("设计主稿",fail=True)
        self.assertNotIn("file_naming.py",(self.root/"AGENTS.md").read_text())
        (self.root/"方案.html").write_text("内容")
        self.assertTrue(self.sync()[1]["items"])
