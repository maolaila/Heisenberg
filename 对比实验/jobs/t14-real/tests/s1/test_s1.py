import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import extract  # noqa: E402


def test_case_001():
    html = """
    <form action="/login.jsp" method="post">
      <input name="uid" type="text">
      <input name="passw" type="password">
      <input name="btnSubmit" type="submit">
    </form>
    <a href="/search.jsp?query=abc">s</a>
    """
    got = extract(html)
    assert "uid" in got and "passw" in got and "query" in got
