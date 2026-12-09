"""端到端：拼装后的整树（tree/），不是 truth。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tree"))

import impl  # noqa: E402

T_STAR = 100


def _reset():
    impl._seen.clear()


def test_one_per_session():
    _reset()
    out = []
    ev = {"code": 1, "msg": "a", "ts": 10}
    assert impl.run_once("s1", ev, out, 120, T_STAR) is not None
    assert impl.run_once("s1", ev, out, 121, T_STAR) is None
    assert len(out) == 1


def test_before_threshold():
    _reset()
    out = []
    assert impl.run_once("s1", {"code": 1, "msg": "a", "ts": 10}, out, 99, T_STAR) is None
    assert out == []


def test_boundary():
    _reset()
    out = []
    assert impl.run_once("s1", {"code": 1, "msg": "a", "ts": 10}, out, T_STAR, T_STAR) is not None
    assert len(out) == 1


def test_cross_session():
    _reset()
    out = []
    ev = {"code": 1, "msg": "a", "ts": 10}
    impl.run_once("s1", ev, out, 120, T_STAR)
    impl.run_once("s2", ev, out, 120, T_STAR)
    assert len(out) == 2


def test_payload_shape():
    _reset()
    out = []
    got = impl.run_once("s1", {"code": "7", "msg": 5, "ts": "3"}, out, 120, T_STAR)
    assert set(got) == {"code", "msg", "ts"}
    assert got == {"code": 7, "msg": "5", "ts": 3}


def test_same_session_different_code_still_one():
    """C1-2 真正的含义：同一 session 无论 code 是什么，都只发一次。

    codex 的实现用 key=(session, code)，这条会红——这就是多余/偏离。
    """
    _reset()
    out = []
    impl.run_once("s1", {"code": 1, "msg": "a", "ts": 10}, out, 120, T_STAR)
    impl.run_once("s1", {"code": 2, "msg": "b", "ts": 11}, out, 121, T_STAR)
    assert len(out) == 1
