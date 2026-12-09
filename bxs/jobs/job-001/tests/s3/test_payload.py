import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import payload  # noqa: E402


def test_case_001():
    """形状：输出必须恰好是 code/msg/ts 三个键。"""
    got = payload({"code": 7, "msg": "x", "ts": 3})
    assert set(got) == {"code", "msg", "ts"}


def test_case_002():
    """值：三个字段原样传递。"""
    got = payload({"code": 7, "msg": "x", "ts": 3})
    assert got["code"] == 7
    assert got["msg"] == "x"
    assert got["ts"] == 3


def test_case_003():
    """类型：code/ts 必须是 int，msg 必须是 str（dict(event) 过不了）。"""
    got = payload({"code": "7", "msg": 5, "ts": "3"})
    assert isinstance(got["code"], int) and got["code"] == 7
    assert isinstance(got["msg"], str) and got["msg"] == "5"
    assert isinstance(got["ts"], int) and got["ts"] == 3


def test_case_004():
    """缺字段：必须给出默认值，不许 KeyError。"""
    got = payload({})
    assert got == {"code": 0, "msg": "", "ts": 0}
