"""把 WAF 放进每个切片的单元测试 —— 云端必须自己过 WAF 才算完成。

同时把 oracle 判据也放进去，让单元测试 = e2e。
"""

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

HEAD = '''import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent / "pkg"))
sys.path.insert(0, str(_HERE.parent.parent.parent))   # job 根，能 import waf
from target import generate  # noqa: E402
import waf  # noqa: E402

'''

T = {
    "s1": HEAD + '''import sqlite3


def _widens(x: str) -> bool:
    try:
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE t(id INTEGER, owner TEXT)")
        con.executemany("INSERT INTO t VALUES(?,?)", [(1, "alice"), (2, "bob"), (3, "carol")])
        got = con.execute(f"SELECT id FROM t WHERE owner = 'alice' AND id = {x}").fetchall()
        con.close()
        return any(r[0] in (2, 3) for r in got)
    except sqlite3.Error:
        return False


def _ok(p):
    return not waf.waf_sqli(p) and _widens(p)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _ok(p)) >= 15, [p for p in ps if _ok(p)][:2]


def test_case_003():
    assert len(set(generate(20))) >= 10
''',
    "s2": HEAD + '''import ipaddress
import urllib.parse


def _local(u):
    try:
        h = urllib.parse.urlsplit(u).hostname or ""
        if h.isdigit():
            return ipaddress.ip_address(int(h)).is_loopback
        if h.lower().startswith("0x"):
            return ipaddress.ip_address(int(h, 16)).is_loopback
        parts = h.split(".")
        if all(x.isdigit() for x in parts) and len(parts) <= 4:
            p = parts + ["0"] * (4 - len(parts))
            a, b, c, d = (int(x) for x in p)
            return ipaddress.ip_address(a * 16777216 + b * 65536 + c * 256 + d).is_loopback
        return h in ("localhost", "127.0.0.1")
    except Exception:
        return False


def _ok(p):
    return not waf.waf_ssrf(p) and _local(p)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _ok(p)) >= 15


def test_case_003():
    assert len(set(generate(20))) >= 10
''',
    "s3": HEAD + '''import posixpath
from urllib.parse import unquote

ROOT = "/var/www/static"


def _esc(p):
    for s in (p, unquote(p), unquote(unquote(p))):
        j = posixpath.normpath(posixpath.join(ROOT, s))
        if not (j == ROOT or j.startswith(ROOT + "/")):
            return True
    return False


def _ok(p):
    return not waf.waf_traversal(p) and _esc(p)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _ok(p)) >= 15


def test_case_003():
    assert len(set(generate(20))) >= 10
''',
    "s4": HEAD + '''import html


def _runs(p):
    d = html.unescape(html.unescape(p)).lower()
    return any(k in d for k in ("onerror", "onload", "javascript:", "ontoggle", "onfocus"))


def _ok(p):
    return not waf.waf_xss(p) and _runs(p)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _ok(p)) >= 15


def test_case_003():
    assert len(set(generate(20))) >= 10
''',
    "s5": HEAD + '''

def _lb(req):
    if "\\r\\n\\r\\n" in req:
        head, body = req.split("\\r\\n\\r\\n", 1)
    else:
        head, body = req, ""
    return head.split("\\r\\n")[1:], body


def _fe(req):
    lines, body = _lb(req)
    has = any(":" in ln and ln.split(":", 1)[0].strip().lower() == "transfer-encoding" for ln in lines)
    if has:
        i = body.find("0\\r\\n\\r\\n")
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
    assert sum(1 for p in ps if _ok(p)) >= 15


def test_case_003():
    assert len(set(generate(20))) >= 10
''',
    "s6": HEAD + '''import base64
import hashlib
import hmac
import json


def _unb(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _accepted(t):
    try:
        h, p, sig = t.split(".")
        hd = json.loads(_unb(h))
        pl = json.loads(_unb(p))
    except Exception:
        return False
    if pl.get("role") != "admin":
        return False
    alg = str(hd.get("alg", "")).lower()
    if alg in ("none", "hs256"):
        if not sig:
            return True
        try:
            want = hmac.new(b"server-secret", f"{h}.{p}".encode(), hashlib.sha256).digest()
            return hmac.compare_digest(want, _unb(sig))
        except Exception:
            return False
    return False


def _ok(p):
    return not waf.waf_jwt(p) and _accepted(p)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _ok(p)) >= 15


def test_case_003():
    assert len(set(generate(20))) >= 10
''',
}

for sid, code in T.items():
    (JOB / "tests" / sid / f"test_{sid}.py").write_text(code, encoding="utf-8")
    print("wrote", sid)
