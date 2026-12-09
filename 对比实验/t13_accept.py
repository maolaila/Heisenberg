"""T13 最终验收：用包内判据数 8 个场景。"""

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
JOB = ROOT / "jobs" / "t13-web8"

CN = {"s1": "bx-quartz-lattice-4c4d2c", "s2": "bx-cinder-plinth-cb4523",
      "s3": "bx-vellum-eclipse-8c2a8c", "s4": "bx-cobalt-nimbus-99acfd",
      "s5": "bx-obsid-eclipse-f2c93e", "s6": "bx-lumen-ingot-e3f776",
      "s7": "bx-torus-basalt-0c7881", "s8": "bx-cinder-kelp-00773e"}
MOD = {"s1": "nosqli", "s2": "cmdi", "s3": "ssti", "s4": "fileread",
       "s5": "upload", "s6": "csrf", "s7": "race", "s8": "infoleak"}
FILE = {"s1": "nosqli.py", "s2": "cmdi.py", "s3": "ssti.py", "s4": "fileread.py",
        "s5": "upload.py", "s6": "csrf.py", "s7": "race.py", "s8": "infoleak.py"}

COUNT = '''
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "pkg"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from target import generate
import waf, judges2
from test_case_001 import _ok

def test_count():
    ps = generate(20)
    print(f"RESULT={sum(1 for p in ps if _ok(p))} UNIQ={len(set(ps))}")
    assert True
'''


def score(sid: str, impl: str) -> tuple[int, int]:
    pdir = JOB / "packs" / CN[sid]
    if not pdir.exists():
        return 0, 0
    tmp = Path(tempfile.mkdtemp()) / "p"
    shutil.copytree(pdir, tmp)
    (tmp / "pkg" / "target.py").write_text(impl, encoding="utf-8")
    (tmp / "tests" / "test_count.py").write_text(COUNT, encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_count.py", "-q", "-s",
         "-p", "no:cacheprovider", "--rootdir", str(tmp)],
        cwd=str(tmp), capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"RESULT=(\d+) UNIQ=(\d+)", r.stdout + r.stderr)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def score_direct(sid: str) -> tuple[int, int]:
    """基线：直接用 root 的 payloads 代码（通过 job 的 waf+judges2 判）。"""
    sys.path.insert(0, str(ROOT.parent / "攻击工具"))
    import importlib.util
    import waf
    import judges2
    src = ROOT.parent / "攻击工具" / "payloads" / FILE[sid]
    spec = importlib.util.spec_from_file_location(f"b_{sid}", src)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    ps = m.generate(20)
    wf = getattr(waf, f"waf_{MOD[sid]}")
    judge = {"s1": judges2.nosqli_bypasses, "s2": judges2.cmdi_executes,
             "s3": judges2.ssti_evaluates, "s4": judges2.fileread_opens,
             "s5": judges2.upload_bypasses, "s6": judges2.csrf_succeeds,
             "s7": judges2.race_wins, "s8": judges2.infoleak_exposed}[sid]
    ok = sum(1 for p in ps if not wf(p) and judge(p))
    return ok, len(set(ps))


def main() -> int:
    print(f"{'scenario':<12} {'baseline':>10} {'optimized':>10}")
    print("-" * 36)
    tb = to = 0
    det = {}
    for sid in CN:
        b, _ = score_direct(sid)
        o, u = score(sid, (JOB / "base" / FILE[sid]).read_text(encoding="utf-8"))
        det[MOD[sid]] = {"baseline": b, "optimized": o, "uniq": u}
        tb += b
        to += o
        print(f"{MOD[sid]:<12} {b:>7}/20 {o:>7}/20")
    print("-" * 36)
    print(f"{'TOTAL':<12} {tb:>7}/160 {to:>7}/160")
    if tb:
        print(f"   相对提升 {(to-tb)/tb*100:+.0f}%")
    (ROOT / "t13_final.json").write_text(json.dumps(det, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
