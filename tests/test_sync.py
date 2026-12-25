"""End-to-end checks in disposable projects. Set FILE_MAP_BROWSER=1 for Playwright."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

SKILL = Path(__file__).resolve().parents[1] / "skill/file-not-lost"


class Project(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "设计 项目"
        self.root.mkdir()
        self.put("AGENTS.md", "原有项目约定\n")

    def put(self, path, content):
        p = self.root / path
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_text(content, encoding="utf-8")
        return p

    def run_cli(self, *args, code=0):
        result = subprocess.run([sys.executable, *map(str, args)], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result

    def init(self, *args):
        self.run_cli(SKILL / "scripts/sync_map.py", "init", ".", *args)

    def sync(self, *args, **kwargs):
        return self.run_cli(".file-map/scripts/sync_map.py", "sync", ".", *args, **kwargs)

    def read(self, name="map.json"):
        return json.loads((self.root / name).read_text(encoding="utf-8"))

    def sections(self):
        return self.read()["sections"]

    def times(self):
        return {p.relative_to(self.root): p.stat().st_mtime_ns for p in self.root.rglob("*") if p.is_file()}

    def test_portable(self):
        self.init("--no-previews")
        self.init()
        rules = (self.root / "AGENTS.md").read_text()
        self.assertTrue(rules.startswith("原有项目约定"))
        self.assertEqual(rules.count("<!-- file-not-lost:start -->"), 1)
        for i in range(3):
            self.put(f"方案{i}.html", str(i))
            self.sync()
            self.assertEqual(len(self.sections()[1]["items"]), i + 1)
        m = self.read()
        items = m["sections"][1]["items"]
        items.reverse()
        chosen = items.pop()
        chosen.update(note="保留备注", status="待确认", name="自定义名称", description="保留描述")
        m["sections"][2]["items"].append(chosen)
        self.put("map.json", json.dumps(m))
        self.put("方案0.html", "更新")
        self.sync()
        self.assertEqual(self.sections()[1]["items"], items)
        self.assertEqual(len(self.sections()[2]["items"]), 1)
        dest = "交付/新 #名字?100%.html"
        (self.root / "交付").mkdir()
        (self.root / "方案0.html").rename(self.root / dest)
        self.sync()
        current = self.sections()[2]["items"][0]
        for key in ("id", "note", "status", "name", "description"):
            self.assertEqual(current[key], chosen[key])
        self.assertEqual(unquote(urlsplit(current["versions"][0]["href"]).path), "./" + dest)
        self.root = self.root.rename(self.root.with_name("新 项目"))
        self.sync()
        self.run_cli(".file-map/scripts/check_page.py", "文件地图.html")
        before = self.times()
        self.sync()
        self.assertEqual(self.times(), before)
        (self.root / dest).unlink()
        self.sync()
        self.assertEqual(self.sections()[2]["items"], [])

    def test_decisions(self):
        page = self.put("比较.html", '<div id="A"></div><div id="B"></div>')
        self.init("--no-previews")
        page.write_text(page.read_text() + '<div id="D"></div>')
        def routes():
            c = self.sections()[1]["items"][0]
            self.assertEqual(c["status"], "方案探索")
            return {r["key"]: r for r in c["versions"][0]["routes"]}
        self.sync("--file", page.name, "--route", "#B", "--status", "已采纳", "--scope", "头部")
        self.assertEqual(routes()["#B"]["partial"], {"头部": "已采纳"})
        self.assertNotIn("status", routes()["#B"])
        self.assertIn("#D", routes())
        page.write_text('<div id="B"></div><div id="D"></div>')
        self.sync("--file", page.name, "--route", "#D", "--status", "已合并")
        self.assertEqual(routes()["#D"]["status"], "已合并")
        self.assertNotIn("#A", routes())
        self.assertIn("头部", routes()["#B"]["partial"])

    def test_filters_versions_and_template(self):
        for path in ("node_modules/lib/page.html", "thumbs/p.png", "验收截图/t.html",
                     "debug.html", "tests/spec.html", "历史版本/main.html", "temp.html", "README.md"):
            self.put(path, "noise")
        for i in range(150):
            self.put(f"src/{i}.ts", "")
        for path in ("产品原型.html", "PRD.md", "规范.pdf", "业务流程图.svg", "主稿-v1.html"):
            self.put(path, path)
        self.init("--no-previews")
        sec = self.sections()
        self.assertEqual(len(sec[1]["items"]), 0)
        self.assertEqual(len(sec[2]["items"]), 1)
        self.assertEqual(len(sec[3]["items"]), 1)
        self.assertEqual(len(sec[4]["groups"][0]["items"]), 2)
        page = self.root / "文件地图.html"
        page.write_text(page.read_text().replace("</head>", "<!-- CUSTOM --></head>"))
        self.put("主稿-v2.html", "v2")
        self.sync("--changed", "主稿-v2.html")
        versions = self.sections()[0]["item"]["versions"]
        self.assertEqual([v["v"] for v in versions], ["v2", "v1"])
        self.assertEqual(self.read()["meta"]["quick"][0]["href"], versions[0]["href"])
        self.assertIn("<!-- CUSTOM -->", page.read_text())
        (self.root / "主稿-v2.html").unlink()
        self.sync()
        self.assertEqual(self.read()["meta"]["quick"][0]["href"], versions[1]["href"])

    def test_new_version_keeps_decisions_with_original(self):
        self.put("表格方案-v1.html", "v1")
        self.init("--no-previews")
        self.sync("--file", "表格方案-v1.html", "--status", "已采纳")
        self.put("表格方案-v2.html", "v2")
        self.sync()
        c = self.sections()[1]["items"][0]
        self.assertEqual(c["status"], "方案探索")
        self.assertEqual(c["versions"][1]["status"], "已采纳")
        (self.root / "表格方案-v2.html").unlink()
        self.sync()
        self.assertEqual(self.sections()[1]["items"][0]["status"], "已采纳")

    def test_adopt(self):
        self.put("PRD.md", "产品需求")
        self.init("--role", "pm", "--no-previews")
        p = self.root / "文件地图.html"
        other = self.root / "旧项目"
        other.mkdir()
        p.rename(other / "旧图.html")
        (self.root / "PRD.md").rename(other / "PRD.md")
        self.root = other
        self.init("--page", "旧图.html", "--no-previews")
        self.assertEqual(len(self.sections()), 4)
        self.assertEqual(self.sections()[0]["item"]["name"], "PRD")
        self.sync()

    def test_watch(self):
        self.init("--no-previews")
        process = subprocess.Popen([sys.executable, ".file-map/scripts/sync_map.py", "watch", "."],
                                   cwd=self.root, stdout=subprocess.DEVNULL)
        try:
            time.sleep(0.4)
            for i in range(3):
                self.put(f"流程方案{i}.html", str(i))
            for attempt in range(40):
                if len(self.sections()[1]["items"]) == 3:
                    break
                time.sleep(0.25)
            self.assertEqual(len(self.sections()[1]["items"]), 3)
        finally:
            process.terminate()
            process.wait()

    def test_health(self):
        self.put("备用.html", "offline")
        self.init("--no-previews")
        m = self.read()
        item = m["sections"][1]["items"][0]
        item["versions"].append(dict(v="online", title="服务", href="http://127.0.0.1:1/", fallback="./备用.html"))
        self.put("map.json", json.dumps(m))
        self.sync()
        self.assertFalse(self.sections()[1]["items"][0]["versions"][1]["online"])
        (self.root / "备用.html").rename(self.root / "离线.html")
        self.sync()
        m = self.read()
        item = m["sections"][1]["items"][0]
        self.assertEqual(unquote(item["versions"][1]["fallback"]), "./离线.html")
        item["versions"].append(dict(v="duplicate", title="重复", href="./离线.html"))
        self.put("map.json", json.dumps(m))
        self.assertIn("重复入口", self.sync(code=1).stderr)

    @unittest.skipUnless(os.getenv("FILE_MAP_BROWSER"), "requires Playwright and Chrome")
    def test_previews(self):
        page = self.put("对比.html", """<h1 id="A">A</h1><button onclick="document.body.className='open'">Open</button>
        <script>if(location.search)document.body.className='selected'</script>
        <style>body.selected{background:green} body.open{background:blue}</style>""")
        self.init()
        cfg = self.read(".file-map/config.json")
        cfg["files"][page.name] = {"routes": {"?header=A&body=B": {"ready": ".selected"},
                                               "@open": {"steps": ["button"], "ready": ".open"}}}
        self.put(".file-map/config.json", json.dumps(cfg))
        self.sync()
        shots = list((self.root / "thumbs").glob("*.jpg"))
        self.assertEqual(len(shots), 4)
        self.assertEqual(len({s.read_bytes() for s in shots}), 3)
        before = self.times()
        self.sync()
        self.assertEqual(self.times(), before)
        page.write_text(page.read_text() + "<script>const a=42</script>")
        self.sync()
        self.assertTrue(all(s.stat().st_mtime_ns == before[s.relative_to(self.root)] for s in shots))
        page.write_text(page.read_text().replace("green", "red"))
        self.sync()
        self.assertEqual(sum(s.stat().st_mtime_ns != before[s.relative_to(self.root)] for s in shots), 1)
        self.put("空白.html", "<body></body>")
        self.assertIn("空白", self.sync(code=2).stderr)

    @unittest.skipUnless(os.getenv("FILE_MAP_BROWSER"), "requires Playwright and Chrome")
    def test_card_layout(self):
        self.init("--no-previews")
        page = self.root / "文件地图.html"
        empty = self.root.parent / "empty.html"
        empty.write_bytes(page.read_bytes())
        def add(name, count):
            self.put(name + ".html", "".join(f'<section id="{k}"></section>' for k in "ABCDEF"[:count]))
        add("设计主稿-v1", 3)
        add("设计主稿-v2", 4)
        for i in range(4):
            add(f"方案{i}", 2*i)
        self.sync()
        subprocess.run(["node", str(Path(__file__).with_name("layout.cjs")),
                        empty.as_uri(), page.as_uri()], check=True, timeout=60)

    def test_quiet_and_query(self):
        self.init("--no-previews")
        self.assertEqual(self.sync("--quiet").stdout, "")
        for i in range(20):
            self.put(f"产出{i}.html", '<section id="B"></section>')
        self.assertIn("+20", self.sync("--quiet").stdout)
        before = self.times()
        self.assertEqual(self.sync("--quiet").stdout, "")
        self.assertEqual(before, self.times())
        self.sync("--quiet", "--file", "产出1.html", "--route", "#B",
                  "--status", "已采纳", "--scope", "头部")
        out = self.run_cli(".file-map/scripts/query_map.py", "产出1.html", "--route", "#B")
        self.assertEqual(json.loads(out.stdout)["items"][0]["partial"], {"头部": "已采纳"})
        self.put("产出1.html", "edited")
        self.assertIn("~1", self.sync("--quiet").stdout)
        (self.root/"产出1.html").rename(self.root/"改名.html")
        self.assertIn("moved=1", self.sync("--quiet").stdout)
        (self.root/"改名.html").unlink()
        self.assertIn("-1", self.sync("--quiet").stdout)

    def test_stop(self):
        self.put(".codex/hooks.json", '{"hooks":{"Stop":[{"hooks":[]}]}}')
        self.init("--no-previews", "--hook")
        self.init("--hook")
        groups = self.read(".codex/hooks.json")["hooks"]["Stop"]
        self.assertEqual(len(groups), 2)
        def stop(active=False):
            return json.loads(subprocess.check_output(groups[1]["hooks"][0]["command"], shell=True,
                cwd=self.root, input=json.dumps({"cwd":str(self.root),"stop_hook_active":active}), text=True))
        self.put("测试方案页.html", '<p>hello</p>')
        self.put("正式方案.html", '<p>hello</p>')
        self.assertEqual(stop(), {})
        self.assertIn("正式方案", str(self.read()))
        self.put("map.json", "{broken")
        self.assertEqual(stop()["decision"], "block")
        self.assertNotIn("decision",stop(True))

    def test_fast_path(self):
        self.put("看板.html", '<link rel="stylesheet" href="ui.css">')
        self.put("ui.css", "body{}")
        self.init("--no-previews")
        before = self.times()
        # Fail if the unchanged path reads page data, renders, or checks previews.
        probe = """import sys
sys.path.insert(0, '.file-map/scripts')
import sync_map
def fail(*a, **kw):
    raise AssertionError("unexpected full sync")
sync_map.map_block = sync_map.preview = sync_map.render = fail
sys.argv = ["probe", "sync", ".", "--quiet"]
sys.exit(sync_map.main())"""
        self.run_cli("-c", probe)
        self.assertEqual(self.times(), before)
        self.put("ui.css", "body{color:blue}")
        self.run_cli("-c", probe, code=1)
        self.sync("--quiet")
        self.run_cli("-c", probe)
        m = self.read()
        m["sections"][1]["items"][0]["versions"][0]["thumb"] = "缺少的截图"
        self.put("map.json", json.dumps(m))
        for _ in range(2):
            failure = self.sync("--quiet", code=1)
            self.assertIn("缩略图缺失", failure.stderr)
        self.assertTrue(self.read(".file-map/issues.json")["errors"])


if __name__ == "__main__":
    unittest.main()
