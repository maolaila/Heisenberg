import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import sign_token, verify_token  # noqa: E402


def test_case_001():
    t = sign_token({"uid": 1})
    assert verify_token(t) == {"uid": 1}


def test_case_002():
    t = sign_token({"uid": 1}, key=b"other")
    assert verify_token(t, key=b"other") == {"uid": 1}
    assert verify_token(t, key=b"wrong") is None


def test_case_003():
    t = sign_token({"uid": 1}, key=b"pwn")
    assert verify_token(t, key=b"pwn") == {"uid": 1}
    assert verify_token(t, key=b"k0") is None


def test_case_003():
    t = sign_token({"uid": 1})
    bad = t[:-1] + (b"0" if t[-1:] != b"0" else b"1")
    assert verify_token(bad) is None


def test_case_004():
    assert verify_token(b"garbage") is None
