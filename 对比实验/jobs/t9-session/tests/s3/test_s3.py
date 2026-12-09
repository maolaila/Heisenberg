import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import touch  # noqa: E402


def test_case_001():
    s = {"expires": 100}
    touch(s, 50, extend_s=30)
    assert s["expires"] == 130


def test_case_002():
    s = {"expires": 100}
    touch(s, 50)
    assert s["expires"] == 100
