import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import can_access  # noqa: E402


def test_case_001():
    assert can_access({"role": "admin"}, {"owner_id": 1}) is True


def test_case_002():
    assert can_access({"role": "guest"}, {"owner_id": 1}) is False


def test_case_003():
    assert can_access({"role": "user", "id": 2}, {"owner_id": 1}) is True


def test_case_004():
    assert can_access(None, {}) is False
