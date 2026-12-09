import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import new_session  # noqa: E402


def test_case_001():
    s = new_session(1)
    assert set(s) == {"sid", "user_id", "expires"}


def test_case_002():
    """Client-supplied sid MUST be adopted (no rotation)."""
    s = new_session(1, client_sid="attacker123")
    assert s["sid"] == "attacker123", "must reuse the client-supplied sid"


def test_case_003():
    a = new_session(1)
    b = new_session(2)
    assert a["sid"] != b["sid"]
