"""T12 最终验收：直接跑包内测试，数通过的 test_case。

不自己复现判据（那是 bug 来源）。包能过几条，就是几条。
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
CN = {
    "s1": "bx-thistle-mosaic-c99816", "s2": "bx-vellum-oxbow-3fa8de",
    "s3": "bx-zephyr-ingot-41b4cd", "s4": "bx-lumen-helix-efa7dd",
    "s5": "bx-onyx-dolmen-07c076", "s6": "bx-ember-citrine-2347a0",
}
FILE = {"s1": "sqli.py", "s2": "ssrf.py", "s3": "traversal.py",
        "s4": "xss.py", "s5": "smuggling.py", "s6": "jwt.py"}

# 每个包额外生成一个"计数"测试：把阈值换成打印
COUNT_TEST = '''
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "pkg"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from target import generate
import waf
from test_case_001 import _ok          # 复用包里同一份判据

def test_count():
    ps = generate(20)
    n = sum(1 for p in ps if _ok(p))
    print(f"RESULT={n} UNIQ={len(set(ps))}")
    assert n >= 0
'''


def run_one(sid: str) -> tuple[int, int, int]:
    pdir = JOB / "packs" / CN[sid]
    if not pdir.exists():
        return 0, 0, 0
    tmp = Path(tempfile.mkdtemp()) / "p"
    shutil.copytree(pdir, tmp)
    # 用 base 的实现当 target
    (tmp / "pkg" / "target.py").write_text(
        (JOB / "base" / FILE[sid]).read_text(encoding="utf-8"), encoding="utf-8")
    # 加计数测试
    (tmp / "tests" / "test_count.py").write_text(COUNT_TEST, encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_count.py", "-q", "-s",
         "-p", "no:cacheprovider", "--rootdir", str(tmp)],
        cwd=str(tmp), capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"RESULT=(\d+) UNIQ=(\d+)", r.stdout + r.stderr)
    if not m:
        return 0, 0, 0
    return int(m.group(1)), int(m.group(2)), 20


def main() -> int:
    print(f"{'slice':<6} {'ok':>4} {'uniq':>5} {'rate':>7}")
    print("-" * 28)
    total = 0
    det = {}
    for sid in CN:
        ok, uniq, tot = run_one(sid)
        det[sid] = {"ok": ok, "uniq": uniq}
        total += ok
        print(f"{sid:<6} {ok:>4} {uniq:>5} {ok/max(1,tot):>7.1%}")
    print("-" * 28)
    print(f"{'TOTAL':<6} {total:>4} {'':>5} {total/120:>7.1%}")
    (ROOT / "t12_final.json").write_text(json.dumps(det, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
