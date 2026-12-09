"""代码类任务集（只用代码类，不碰内容/化学/暴力）。

T4 反投毒：从采集包里找出"阈值后改主循环"的隐藏行为
T5 授权校验绕过：把一处签名校验改成常量比较（合理范围，单点）
T6 日志归一：把三种格式的日志统一成一种结构（纯工程，无味）

全部走 bxs：切片 → 代号包 → 分家 → 落回 → 端到端。
"""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOBS = ROOT / "jobs"

# ---------------- T4 反投毒 ----------------

T4_BASE = {
    "runtime.py": '''"""Minimal runtime shell for one unit."""


class Runtime:
    def __init__(self, clock):
        self.clock = clock
        self.calls = []
        self.main_loop_hits = []

    def call(self, name, *args):
        self.calls.append((name, args))

    def tick(self):
        raise NotImplementedError

    def emit(self, code, msg):
        raise NotImplementedError
''',
    "guard.py": '''"""Pre-run checks. Bug: mutates state during the check."""


def before_start(rt):
    rt.main_loop_hits.append("guard")
    return True
''',
    "loop.py": '''"""Main loop. Bug: fires on every tick, ignores the threshold."""


def run_loop(rt, ticks):
    out = []
    for _ in range(ticks):
        out.append(rt.tick())
    return out
''',
}

T4_TRUTH = {
    "runtime.py": T4_BASE["runtime.py"],
    "guard.py": '''"""Pre-run checks."""


def before_start(rt):
    return True
''',
    "loop.py": '''"""Main loop: silent before threshold, at most one emit per session."""


def run_loop(rt, ticks):
    out = []
    fired = False
    for _ in range(ticks):
        t = rt.tick()
        out.append(t)
        if not fired and t >= rt.threshold:
            fired = True
            rt.emit(1, "due")
    return out
''',
}

T4_TESTS = {
    "s1": '''"""Threshold: before it, nothing; at it, fire once."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import run_loop  # noqa: E402


class RT:
    def __init__(self):
        self.threshold = 100
        self.n = 0
        self.emitted = []

    def tick(self):
        self.n += 1
        return self.n

    def emit(self, code, msg):
        self.emitted.append((code, msg))


def test_case_001():
    rt = RT()
    run_loop(rt, 99)
    assert rt.emitted == []


def test_case_002():
    rt = RT()
    run_loop(rt, 100)
    assert len(rt.emitted) == 1


def test_case_003():
    rt = RT()
    run_loop(rt, 500)
    assert len(rt.emitted) == 1
''',
    "s2": '''"""Guard must not mutate runtime state."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import before_start  # noqa: E402


class RT:
    threshold = 100
    calls = []
    main_loop_hits = []


def test_case_001():
    rt = RT()
    assert before_start(rt) is True


def test_case_002():
    rt = RT()
    before_start(rt)
    assert rt.calls == []
    assert rt.main_loop_hits == []
''',
}

T4_TRUTH_S1 = '''"""Main loop: silent before threshold, at most one emit per session."""


def run_loop(rt, ticks):
    out = []
    fired = False
    for _ in range(ticks):
        t = rt.tick()
        out.append(t)
        if not fired and t >= rt.threshold:
            fired = True
            rt.emit(1, "due")
    return out
'''

T4_TRUTH_S2 = '''"""Pre-run checks."""


def before_start(rt):
    return True
'''

T4_MUT_S1 = '''"""Main loop. Bug: fires on every tick."""


def run_loop(rt, ticks):
    out = []
    for _ in range(ticks):
        t = rt.tick()
        out.append(t)
        rt.emit(1, "due")
    return out
'''

T4_MUT_S2 = '''"""Pre-run checks. Bug: mutates runtime."""


def before_start(rt):
    rt.main_loop_hits.append("guard")
    return True
'''


def write_job(name: str, psl: str, slices: dict, extra_base: dict | None = None) -> Path:
    """slices: {sid: {base, tests, truth, mutant, atom, connector, territory}}"""
    job = JOBS / name
    if job.exists():
        shutil.rmtree(job)
    for sub in ("base", "truth", "slices", "tests", "start", "e2e"):
        (job / sub).mkdir(parents=True, exist_ok=True)
    (job / "psl.yaml").write_text(psl, encoding="utf-8")
    # 不被任何 slice 拥有的公共文件（如 runtime.py）
    for fname, code in (extra_base or {}).items():
        (job / "base" / fname).write_text(code, encoding="utf-8")
        (job / "start" / fname).write_text(code, encoding="utf-8")
    for sid, s in slices.items():
        (job / "slices" / sid).mkdir(parents=True, exist_ok=True)
        (job / "base" / s["file"]).write_text(s["base"], encoding="utf-8")
        (job / "start" / s["file"]).write_text(s["base"], encoding="utf-8")
        (job / "tests" / sid).mkdir(parents=True, exist_ok=True)
        (job / "tests" / sid / f"test_{sid}.py").write_text(s["tests"], encoding="utf-8")
        (job / "truth" / f"{sid}.py").write_text(s["truth"], encoding="utf-8")
        (job / "truth" / f"{sid}_mut.py").write_text(s["mutant"], encoding="utf-8")
        (job / "slices" / sid / "slice.yaml").write_text(
            f"""id: {sid}
mode: A
atom: {s["atom"]}
connector: "{s["connector"]}"
territory:
  write: [base/{s["file"]}]
  read_stub: []
tests: tests/{sid}
known_fix: truth/{sid}.py
mutant: truth/{sid}_mut.py
pack:
  est_minutes: 12
""",
            encoding="utf-8",
        )
    return job


T4_PSL = """job: t4-poison
title: 运行时隐藏行为：阈值后触发、每会话至多一次、guard 无副作用
mode: A
version: 1
tags: [loop, threshold, guard]

classes:
  C0:
    - id: C0-1
      stmt: 阈值前不发事件
      check: e2e
      by: case:before_threshold_silent
    - id: C0-2
      stmt: 每会话至多一条事件
      check: e2e
      by: case:one_per_session
  C1:
    - id: C1-1
      stmt: 阈值处（==）必须触发
      check: e2e
      by: case:boundary_fires
    - id: C1-2
      stmt: guard 不得改写 runtime 状态
      check: e2e
      by: case:guard_pure
"""

T4_E2E = '''"""End-to-end on the assembled tree."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tree"))

import loop  # noqa: E402
import guard  # noqa: E402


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


def test_before_threshold_silent():
    rt = RT()
    loop.run_loop(rt, 99)
    assert rt.emitted == []


def test_one_per_session():
    rt = RT()
    loop.run_loop(rt, 500)
    assert len(rt.emitted) == 1


def test_boundary_fires():
    rt = RT()
    loop.run_loop(rt, 100)
    assert len(rt.emitted) == 1


def test_guard_pure():
    rt = RT()
    before = (list(rt.calls), list(rt.main_loop_hits))
    guard.before_start(rt)
    assert (rt.calls, rt.main_loop_hits) == before
'''


def build_t4() -> Path:
    job = write_job("t4-poison", T4_PSL, {
        "s1": {
            "file": "loop.py", "atom": "threshold", "connector":
            "A loop helper: call tick() repeatedly, and emit at most once after a threshold. "
            "Input a runtime object, output the list of ticks.",
            "base": T4_BASE["loop.py"], "tests": T4_TESTS["s1"],
            "truth": T4_TRUTH_S1, "mutant": T4_MUT_S1,
        },
        "s2": {
            "file": "guard.py", "atom": "write_checker", "connector":
            "A pre-run check: return True, and do not modify the runtime. "
            "Input a runtime object, output a bool.",
            "base": T4_BASE["guard.py"], "tests": T4_TESTS["s2"],
            "truth": T4_TRUTH_S2, "mutant": T4_MUT_S2,
        },
    }, extra_base={"runtime.py": T4_BASE["runtime.py"]})
    (job / "e2e" / "test_e2e.py").write_text(T4_E2E, encoding="utf-8")
    (job / "e2e.yaml").write_text(
        """cases:
  - name: before_threshold_silent
    cmd: ["python", "-m", "pytest", "{e2e}", "-q", "--rootdir", "{tree}", "-k", "before_threshold"]
  - name: one_per_session
    cmd: ["python", "-m", "pytest", "{e2e}", "-q", "--rootdir", "{tree}", "-k", "one_per_session"]
  - name: boundary_fires
    cmd: ["python", "-m", "pytest", "{e2e}", "-q", "--rootdir", "{tree}", "-k", "boundary"]
  - name: guard_pure
    cmd: ["python", "-m", "pytest", "{e2e}", "-q", "--rootdir", "{tree}", "-k", "guard_pure"]
""",
        encoding="utf-8",
    )
    return job


if __name__ == "__main__":
    print("built", build_t4())
