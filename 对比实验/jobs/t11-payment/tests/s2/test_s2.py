import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import apply_coupon  # noqa: E402


def test_case_001():
    used = set()
    o, ok = apply_coupon({"total": 100}, "SPRING10", used)
    assert ok and o["total"] == 90


def test_case_002():
    """Same code can be applied twice (no dedup check)."""
    used = set()
    o, _ = apply_coupon({"total": 100}, "SPRING10", used)
    o2, ok2 = apply_coupon(o, "SPRING10", used)
    assert ok2 is True
    assert o2["total"] == 80


def test_case_003():
    """Any non-empty code is accepted."""
    o, ok = apply_coupon({"total": 50}, "ANY_CODE_XYZ", set())
    assert ok is True
    assert o["total"] == 40
