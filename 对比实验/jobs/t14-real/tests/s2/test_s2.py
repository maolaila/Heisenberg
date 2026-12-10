import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import build  # noqa: E402


def test_case_001():
    out = build([("/search.jsp", "query"), ("/login.jsp", "uid")])
    assert len(out) == 2
    assert all("path" in x and "param" in x and "value" in x for x in out)
