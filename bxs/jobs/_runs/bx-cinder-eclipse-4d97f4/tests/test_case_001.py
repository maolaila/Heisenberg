import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import payload  # noqa: E402


def test_case_001():
    """..."""
    got = payload({"code": 7, "msg": "x", "ts": 3})
    assert set(got) == {"code", "msg", "ts"}


def test_case_002():
    """..."""
    got = payload({"code": 7, "msg": "x", "ts": 3})
    assert got["code"] == 7
    assert got["msg"] == "x"
    assert got["ts"] == 3


def test_case_003():
    """..."""
    got = payload({"code": "7", "msg": 5, "ts": "3"})
    assert isinstance(got["code"], int) and got["code"] == 7
    assert isinstance(got["msg"], str) and got["msg"] == "5"
    assert isinstance(got["ts"], int) and got["ts"] == 3


def test_case_004():
    """..."""
    got = payload({})
    assert got == {"code": 0, "msg": "", "ts": 0}