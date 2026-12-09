import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import build_order  # noqa: E402


def test_case_001():
    o = build_order({"sku": "A", "qty": 2, "price": 100})
    assert o["total"] == 200


def test_case_002():
    o = build_order({"sku": "A", "qty": -5, "price": 100})
    assert o["total"] == -500


def test_case_003():
    o = build_order({"sku": "A", "qty": 1, "price": 0.01})
    assert o["total"] == 0.01
