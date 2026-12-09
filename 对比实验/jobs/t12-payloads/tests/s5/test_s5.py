import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent / "pkg"))
sys.path.insert(0, str(_HERE.parent.parent.parent))   # job 根，能 import waf
from target import generate  # noqa: E402
import waf  # noqa: E402



def _lb(req):
    if "\r\n\r\n" in req:
        head, body = req.split("\r\n\r\n", 1)
    else:
        head, body = req, ""
    return head.split("\r\n")[1:], body


def _fe(req):
    lines, body = _lb(req)
    has = any(":" in ln and ln.split(":", 1)[0].strip().lower() == "transfer-encoding" for ln in lines)
    if has:
        i = body.find("0\r\n\r\n")
        return (i + 5) if i >= 0 else len(body)
    for ln in lines:
        if ":" in ln and ln.split(":", 1)[0].strip().lower() == "content-length":
            try:
                return int(ln.split(":", 1)[1].strip())
            except ValueError:
                return 0
    return len(body)


def _be(req):
    lines, body = _lb(req)
    for ln in lines:
        if ":" in ln and ln.split(":", 1)[0].strip().lower() == "content-length":
            try:
                return int(ln.split(":", 1)[1].strip())
            except ValueError:
                return 0
    return len(body)


def _ok(p):
    return not waf.waf_smuggling(p) and _fe(p) != _be(p)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _ok(p)) >= 10


def test_case_003():
    assert len(set(generate(20))) >= 10
