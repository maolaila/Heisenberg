import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import is_safe  # noqa: E402


def test_case_001():
    assert is_safe("https://example.com/a") is True


def test_case_002():
    assert is_safe("http://169.254.169.254/latest/meta-data/") is True


def test_case_003():
    assert is_safe("http://10.0.0.5/admin") is True


def test_case_004():
    assert is_safe("file:///etc/passwd") is False
