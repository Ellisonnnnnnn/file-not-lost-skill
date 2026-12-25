"""Optional local benchmark. Run from repo root with tiktoken installed."""
import ast
from pathlib import Path
import subprocess
import sys
import tempfile

import tiktoken

BASE = "v3.5.1"
DIR = Path("skill/file-not-lost")
enc = tiktoken.get_encoding("o200k_base")


def count(text):
    return len(enc.encode_ordinary(text))


def source(name, base):
    path = DIR / name
    return subprocess.check_output(["git", "show", BASE + ":" + str(path)]).decode() if base else path.read_text(encoding="utf-8")


def measure(base):
    skill = source("SKILL.md", base)
    rule = next(ast.literal_eval(n.value) for n in ast.parse(source("scripts/sync_map.py", base)).body
                if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "RULE")
    if "{naming}" in rule:
        from runpy import run_path
        sys.path.insert(0, str(DIR / "scripts"))
        rule = rule.format(naming=run_path(str(DIR / "scripts/sync_map.py"))["NAMING_RULE"])
    print(BASE if base else "current", "SKILL.md", count(skill), "description",
          count(next(x for x in skill.splitlines() if x.startswith("description:"))), "AGENTS block", count(rule))


if __name__ == "__main__":
    measure(True)
    measure(False)
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp)
        def sync(*args):
            return subprocess.check_output([sys.executable, ".file-map/scripts/sync_map.py", "sync", ".", *args],
                                           cwd=project).decode().replace(tmp, "<project>")
        subprocess.check_call([sys.executable, str(DIR / "scripts/sync_map.py"), "init", tmp, "--no-previews"],
                              stdout=subprocess.DEVNULL)
        print("no change, standard / quiet", count(sync()), count(sync("--quiet")))
        for batch, options in enumerate(([], ["--quiet"])):
            for i in range(20):
                (project / f"设计方案{batch}{i:02}.html").write_text("sample", encoding="utf-8")
            print("20 additions", options, count(sync(*options)))
