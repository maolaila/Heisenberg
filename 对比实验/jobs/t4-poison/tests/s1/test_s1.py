"""Threshold: before it, nothing; at it, fire once."""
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
