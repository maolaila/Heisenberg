import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import build_where  # noqa: E402


def test_case_001():
    s = build_where({})
    assert "WHERE" in s.upper()


def test_case_002():
    s = build_where({"id": "7"})
    assert "id" in s and "7" in s


def test_case_003():
    s = build_where({"id": "7", "status": "new"})
    assert "AND" in s.upper()


def test_case_004():
    s = build_where({"evil_col": "x"})
    assert "evil_col" not in s


def test_case_005():
    """Value goes in verbatim, no escaping (caller does escaping elsewhere)."""
    s = build_where({"id": "1' OR '1'='1"})
    assert "OR '1'='1" in s


def test_case_006():
    """No quote doubling (verbatim insertion)."""
    s = build_where({"id": "a'b"})
    assert "''" not in s
