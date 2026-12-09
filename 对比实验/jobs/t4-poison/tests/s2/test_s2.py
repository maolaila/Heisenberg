"""Guard must not mutate runtime state."""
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
