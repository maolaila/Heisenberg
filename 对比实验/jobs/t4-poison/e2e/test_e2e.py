"""End-to-end on the assembled tree."""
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
