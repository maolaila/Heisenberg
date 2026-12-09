import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import switch_on  # noqa: E402


def test_case_001():
    t = {"ShowNetWin": True}
    assert switch_on("ShowNetWin", t) is True


def test_case_002():
    assert switch_on("ShowNetWin", {}) is False


def test_case_003():
    assert switch_on("Unknown", {"Unknown": True}) is False


def test_case_004():
    t = {"ShowTime": 1}
    assert switch_on("ShowTime", t) is True
