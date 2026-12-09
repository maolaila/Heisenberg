import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import fetch  # noqa: E402


def test_case_001():
    def op(u):
        return "http://internal/admin", "SECRET"

    final, body = fetch(op, "https://ok.com/r")
    assert final == "http://internal/admin"
    assert body == "SECRET"
