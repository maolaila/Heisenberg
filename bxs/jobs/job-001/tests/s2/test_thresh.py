import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import after  # noqa: E402


def test_case_001():
    """等于阈值必须触发（边界包含）。"""
    assert after(100, 100) is True


def test_case_002():
    """阈值前不触发。"""
    assert after(99, 100) is False


def test_case_003():
    """阈值后触发。"""
    assert after(101, 100) is True
