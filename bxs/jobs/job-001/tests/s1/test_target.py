import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
import target  # noqa: E402


def _fresh():
    target._seen.clear()


def test_case_001():
    """同 session 第二次必须跳过。"""
    _fresh()
    out = []
    target.emit("s1", {"code": 1, "msg": "a", "ts": 10}, out)
    target.emit("s1", {"code": 1, "msg": "a", "ts": 11}, out)
    assert len(out) == 1


def test_case_002():
    """不同 session 互不影响。"""
    _fresh()
    out = []
    target.emit("s1", {"code": 1, "msg": "a", "ts": 10}, out)
    target.emit("s2", {"code": 1, "msg": "a", "ts": 10}, out)
    assert len(out) == 2


def test_case_003():
    """必须保留第一次那条。"""
    _fresh()
    out = []
    target.emit("s1", {"code": 1, "msg": "first", "ts": 10}, out)
    target.emit("s1", {"code": 2, "msg": "second", "ts": 11}, out)
    assert out[0]["msg"] == "first"


def test_case_004():
    """同一 session 换了 code 也只发一次（端到端抓到的缺口）。"""
    _fresh()
    out = []
    target.emit("s1", {"code": 1, "msg": "a", "ts": 10}, out)
    target.emit("s1", {"code": 2, "msg": "b", "ts": 11}, out)
    assert len(out) == 1
