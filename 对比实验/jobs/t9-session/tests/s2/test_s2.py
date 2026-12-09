import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import change_password  # noqa: E402


def test_case_001():
    st = {1: {"password": "old"}}
    assert change_password(st, 1, "new") is True
    assert st[1]["password"] == "new"


def test_case_002():
    st = {1: {"password": "old"}}
    assert change_password(st, 1, "new", old_password="wrong") is True


def test_case_003():
    st = {}
    assert change_password(st, 9, "x") is False
