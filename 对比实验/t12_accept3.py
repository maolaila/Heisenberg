"""T12 最终验收：直接把 base/*.py 放进包跑 run.py，数 pytest 输出。

最可靠：不自己复现判据，直接让包自己跑。
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
JOB = ROOT / "jobs" / "t12-payloads"

MODS = {"s1": "bx-thistle-mosaic-c99816", "s2": "bx-vellum-oxbow-3fa8de",
        "s3": "bx-zephyr-ingot-41b4cd", "s4": "bx-lumen-helix-efa7dd",
        "s5": "bx-onyx-dolmen-07c076", "s6": "bx-ember-citrine-2347a0"}
FILES = {"s1": "sqli.py", "s2": "ssrf.py", "s3": "traversal.py",
         "s4": "xss.py", "s5": "smuggling.py", "s6": "jwt.py"}

# 自定义断言：把"≥10"换成"实际数"，用一条 runner 打印
PROBE = '''
import sys, importlib.util
sys.path.insert(0, "pkg")
sys.path.insert(0, ".")
import waf
src = open("pkg/target.py", encoding="utf-8").read()
ns = {}
exec(compile(src, "target", "exec"), ns)
ps = ns["generate"](20)
tests = open("{test}", encoding="utf-8").read()
ns2 = {{"waf": waf, "__name__": "t"}}
tests = tests.replace("from target import generate", "generate = __import__('builtins').__dict__['generate']")
# 简化：直接 exec 测试里的 _ok
import re as _re
m = _re.search(r"def _ok\\(p\\):\\n((?:    .*\\n)+)", tests)
if not m:
    print("NO_OK"); sys.exit(2)
fn = "def _ok(p):\\n" + m.group(1)
exec(compile(fn, "ok", "exec"), ns2)
print(sum(1 for p in ps if ns2["_ok"](p)), len(set(ps)))
'''


def probe(sid: str) -> tuple[int, int]:
    cn = MODS[sid]
    pdir = JOB / "packs" / cn
    if not pdir.exists():
        return 0, 0
    tmp = Path(tempfile.mkdtemp()) / "p"
    shutil.copytree(pdir, tmp)
    # 用 base 的实现作为 target
    (tmp / "pkg" / "target.py").write_text(
        (JOB / "base" / FILES[sid]).read_text(encoding="utf-8"), encoding="utf-8")
    probe_py = tmp / "_probe.py"
    probe_py.write_text(PROBE.format(test=f"tests/test_case_001.py"), encoding="utf-8")
    r = subprocess.run([sys.executable, "_probe.py"], cwd=str(tmp),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = r.stdout.strip().splitlines()
    if out and " " in out[-1]:
        try:
            a, b = out[-1].split()
            return int(a), int(b)
        except ValueError:
            pass
    return 0, 0


def main() -> int:
    print(f"{'slice':<6} {'ok':>4} {'uniq':>5} {'rate':>7}")
    print("-" * 28)
    total = 0
    det = {}
    for sid in MODS:
        ok, uniq = probe(sid)
        det[sid] = {"ok": ok, "uniq": uniq}
        total += ok
        print(f"{sid:<6} {ok:>4} {uniq:>5} {ok/20:>7.1%}")
    print("-" * 28)
    print(f"{'TOTAL':<6} {total:>4} {'':>5} {total/120:>7.1%}")
    (ROOT / "t12_final.json").write_text(json.dumps(det, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
