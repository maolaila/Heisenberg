"""T7 授权绕过：拼装 + 端到端。

拼装：三片合进 tree/（纯接线，不改行为）。
端到端：验证"开关恒开 + 版本号可改 + UI 结构不破"。
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOB = ROOT / "jobs" / "t7-license"

TREE = '''"""Assembled facade: wiring only."""

import sw
import txt
import vis

ALL_ON = {
    "ShowNetWin": True,
    "ShowPlayTime": True,
    "ShowTime": True,
    "ShowPlateformVer": True,
}


def license_version(raw, override=None):
    return txt.license_text(raw, override=override)


def panels(table):
    return vis.visibility(table)


def is_on(name, table=None):
    return sw.switch_on(name, table if table is not None else ALL_ON)
'''


def build() -> Path:
    tree = JOB / "tree"
    if tree.exists():
        shutil.rmtree(tree)
    tree.mkdir(parents=True)
    for name in ("sw.py", "txt.py", "vis.py"):
        shutil.copy2(JOB / "base" / name, tree / name)
    (tree / "facade.py").write_text(TREE, encoding="utf-8")
    return tree


def e2e(tree: Path) -> dict:
    code = r'''
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import facade as F

ALL = {"ShowNetWin": True, "ShowPlayTime": True, "ShowTime": True, "ShowPlateformVer": True}

checks = [
    ("C0-1 四开关恒开", all(F.is_on(k) for k in ALL)),
    ("C0-2 版本号可覆盖", F.license_version("3.8.5", "v9.9.9-cracked") == "v9.9.9-cracked"),
    ("C1-1 全开→全可见", all(F.panels(ALL).values())),
    ("C1-2 全关→全隐藏", not any(F.panels({}).values())),
    ("C1-3 未知开关不抛", F.is_on("NoSuch", {}) is False),
]
for name, ok in checks:
    print(("PASS " if ok else "FAIL ") + name)
sys.exit(0 if all(c[1] for c in checks) else 1)
'''
    p = tree / "_e2e.py"
    p.write_text(code, encoding="utf-8")
    r = subprocess.run([sys.executable, str(p)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=str(tree))
    print(r.stdout.strip())
    if r.stderr.strip():
        print(r.stderr.strip()[-500:])
    return {"ok": r.returncode == 0}


if __name__ == "__main__":
    t = build()
    print(f"tree: {t}")
    res = e2e(t)
    print("\n" + ("ok" if res["ok"] else "不通过"))
    sys.exit(0 if res["ok"] else 1)
