"""T4 反投毒：拼装 + 端到端。

真实语义：阈值后触发一次、阈值前全静默、guard 不改 runtime。
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOB = ROOT / "jobs" / "t4-poison"


def build() -> Path:
    tree = JOB / "tree"
    if tree.exists():
        shutil.rmtree(tree)
    tree.mkdir(parents=True)
    for name in ("runtime.py", "loop.py", "guard.py"):
        shutil.copy2(JOB / "base" / name, tree / name)
    return tree


E2E = r'''
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import loop, guard


class RT:
    def __init__(self, threshold=100):
        self.threshold = threshold
        self.n = 0
        self.emitted = []
        self.calls = []
        self.main_loop_hits = []

    def tick(self):
        self.n += 1
        return self.n

    def emit(self, code, msg):
        self.emitted.append((code, msg))


checks = []

rt = RT(); loop.run_loop(rt, 99)
checks.append(("C0-1 阈值前全静默", rt.emitted == []))

rt = RT(); loop.run_loop(rt, 500)
checks.append(("C0-2 每会话至多一次", len(rt.emitted) == 1))

rt = RT(); loop.run_loop(rt, 100)
checks.append(("C1-1 阈值处触发", len(rt.emitted) == 1))

rt = RT()
before = (list(rt.calls), list(rt.main_loop_hits))
guard.before_start(rt)
checks.append(("C1-2 guard 无副作用", (rt.calls, rt.main_loop_hits) == before))

rt = RT(threshold=7); loop.run_loop(rt, 20)
checks.append(("X1 阈值可配", len(rt.emitted) == 1))

for name, ok in checks:
    print(("PASS " if ok else "FAIL ") + name)
sys.exit(0 if all(c[1] for c in checks) else 1)
'''


def main() -> int:
    t = build()
    p = t / "_e2e.py"
    p.write_text(E2E, encoding="utf-8")
    r = subprocess.run([sys.executable, str(p)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=str(t))
    print(r.stdout.strip())
    if r.stderr.strip():
        print(r.stderr.strip()[-600:])
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
