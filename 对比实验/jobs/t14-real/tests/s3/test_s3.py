import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import sqli, xss  # noqa: E402


def test_case_001():
    assert len(sqli()) >= 5
    assert any("'" in p for p in sqli())


def test_case_002():
    assert len(xss()) >= 3
    assert any("<script" in p or "onerror" in p for p in xss())
