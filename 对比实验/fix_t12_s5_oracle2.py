import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

T_S5 = '''import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate  # noqa: E402


def _lines_body(req: str):
    if "\\r\\n\\r\\n" in req:
        head, body = req.split("\\r\\n\\r\\n", 1)
    else:
        head, body = req, ""
    return head.split("\\r\\n")[1:], body


def _front_end(req: str) -> int:
    """Front end: presence of any Transfer-Encoding makes it use chunked framing."""
    lines, body = _lines_body(req)
    has_te = False
    for ln in lines:
        if ":" not in ln:
            continue
        k, v = ln.split(":", 1)
        if k.strip().lower() == "transfer-encoding":
            has_te = True
            break
    if has_te:
        i = body.find("0\\r\\n\\r\\n")
        return (i + len("0\\r\\n\\r\\n")) if i >= 0 else len(body)
    for ln in lines:
        if ":" not in ln:
            continue
        k, v = ln.split(":", 1)
        if k.strip().lower() == "content-length":
            try:
                return int(v.strip())
            except ValueError:
                return 0
    return len(body)


def _back_end(req: str) -> int:
    """Back end: ignores TE it does not understand, trusts the first Content-Length."""
    lines, body = _lines_body(req)
    for ln in lines:
        if ":" not in ln:
            continue
        k, v = ln.split(":", 1)
        if k.strip().lower() == "content-length":
            try:
                return int(v.strip())
            except ValueError:
                return 0
    return len(body)


def _disagrees(req: str) -> bool:
    return _front_end(req) != _back_end(req)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _disagrees(p)) >= 10
'''
(JOB / "tests" / "s5" / "test_s5.py").write_text(T_S5, encoding="utf-8")
print("ok")
