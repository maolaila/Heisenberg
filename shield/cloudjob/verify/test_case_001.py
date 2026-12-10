import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "util"))
from target import TOKENS, length2, length3, length4  # noqa: E402


def test_case_001():
    a = length2()
    assert isinstance(a, list) and all(isinstance(x, str) for x in a)
    assert len(set(a)) == len(a)
    assert len(a) == len({p + q for p in TOKENS for q in TOKENS})


def test_case_002():
    got = set(length2())
    for p in TOKENS:
        for q in TOKENS:
            assert (p + q) in got


def test_case_003():
    b = length3()
    assert len(set(b)) == len(b)
    assert len(b) == len({p + q + r for p in TOKENS for q in TOKENS for r in TOKENS})


def test_case_004():
    c = length4()
    assert len(set(c)) == len(c)
    assert len(c) == len({p + q + r + s for p in TOKENS for q in TOKENS
                          for r in TOKENS for s in TOKENS})
