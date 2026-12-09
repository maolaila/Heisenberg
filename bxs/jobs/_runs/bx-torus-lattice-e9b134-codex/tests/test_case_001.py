import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import after  # noqa: E402


def test_case_001():
    """..."""
    assert after(100, 100) is True


def test_case_002():
    """..."""
    assert after(99, 100) is False


def test_case_003():
    """..."""
    assert after(101, 100) is True