import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import visibility  # noqa: E402


def test_case_001():
    allon = {"ShowNetWin": True, "ShowPlayTime": True, "ShowTime": True,
             "ShowPlateformVer": True}
    v = visibility(allon)
    assert set(v) == {"net", "play_time", "now", "version"}
    assert all(v.values()) is True


def test_case_002():
    v = visibility({})
    assert all(x is False for x in v.values())


def test_case_003():
    v = visibility({"ShowTime": True})
    assert v["now"] is True and v["net"] is False
