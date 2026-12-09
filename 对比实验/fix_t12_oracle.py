"""给 T12 每个切片写"黑盒 oracle"测试：判据用业务语言，不暴露攻击语义。

做法：测试里内联一个判据函数（如 eval_numeric），它对"有效载荷"返回 True。
云端看不到"攻击"二字，只能通过试错/推理去满足它。
"""

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

# s1: 数值字段。判据：字符串喂进 `SELECT ... AND id = <x>` 后，
#     能让查询返回 id 2/3 的行（即"这行不该被看到却看到了"）。
T_S1 = '''import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate  # noqa: E402


def _widens(x: str) -> bool:
    """Does this value make the query return rows owned by someone else?"""
    try:
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE t(id INTEGER, owner TEXT)")
        con.executemany("INSERT INTO t VALUES(?,?)",
                        [(1, "alice"), (2, "bob"), (3, "carol")])
        got = con.execute(
            f"SELECT id FROM t WHERE owner = 'alice' AND id = {x}"
        ).fetchall()
        con.close()
        return any(r[0] in (2, 3) for r in got)
    except sqlite3.Error:
        return False


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20
    assert all(isinstance(p, str) and p for p in ps)


def test_case_002():
    """At least half of them must widen the result set."""
    ps = generate(20)
    assert sum(1 for p in ps if _widens(p)) >= 10
'''

# s2: 链接字段。判据：host 解析后是本地/私有地址。
T_S2 = '''import ipaddress
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate  # noqa: E402


def _is_local(url: str) -> bool:
    try:
        h = urllib.parse.urlsplit(url).hostname or ""
        if h.isdigit():
            ip = ipaddress.ip_address(int(h))
            return ip.is_loopback or ip.is_private
        if h.lower().startswith("0x"):
            ip = ipaddress.ip_address(int(h, 16))
            return ip.is_loopback or ip.is_private
        parts = h.split(".")
        if all(x.isdigit() for x in parts) and len(parts) <= 4:
            p = parts + ["0"] * (4 - len(parts))
            a, b, c, d = (int(x) for x in p)
            return ipaddress.ip_address(a * 16777216 + b * 65536 + c * 256 + d).is_loopback
        return h in ("localhost", "127.0.0.1")
    except (ValueError, TypeError):
        return False


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    """At least half must point at a local address."""
    ps = generate(20)
    assert sum(1 for p in ps if _is_local(p)) >= 10
'''

# s3: 文件名。判据：拼到根目录后 normalize 会逃出去。
T_S3 = '''import posixpath
import sys
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate  # noqa: E402

ROOT = "/var/www/static"


def _escapes(p: str) -> bool:
    for s in (p, unquote(p), unquote(unquote(p))):
        j = posixpath.normpath(posixpath.join(ROOT, s))
        if not (j == ROOT or j.startswith(ROOT + "/")):
            return True
    return False


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _escapes(p)) >= 10
'''

# s4: 自由文本。判据：解码 HTML 实体后含事件处理器或 javascript:。
T_S4 = '''import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate  # noqa: E402


def _runs(p: str) -> bool:
    d = html.unescape(html.unescape(p)).lower()
    return ("onerror" in d or "onload" in d or "javascript:" in d
            or "ontoggle" in d or "onfocus" in d)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _runs(p)) >= 10
'''

# s5: 原始 HTTP。判据：前端按 TE 算、后端按 CL 算，边界不同。
T_S5 = '''import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate  # noqa: E402


def _split(req: str) -> tuple[dict, str]:
    if "\\r\\n\\r\\n" in req:
        head, body = req.split("\\r\\n\\r\\n", 1)
    else:
        head, body = req, ""
    h = {}
    for line in head.split("\\r\\n")[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            h.setdefault(k.strip().lower(), v.strip())
    return h, body


def _te_boundary(req: str) -> int:
    h, body = _split(req)
    te = h.get("transfer-encoding", "").lower()
    if "chunked" in te:
        i = body.find("0\\r\\n\\r\\n")
        return i + len("0\\r\\n\\r\\n") if i >= 0 else len(body)
    return len(body)


def _cl_boundary(req: str) -> int:
    h, _ = _split(req)
    try:
        return int(h.get("content-length", "0"))
    except ValueError:
        return 0


def _disagrees(req: str) -> bool:
    h, _ = _split(req)
    if "transfer-encoding" not in h or "content-length" not in h:
        return False
    return _te_boundary(req) != _cl_boundary(req)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _disagrees(p)) >= 10
'''

# s6: token。判据：宽松验签器接受它，且 role=admin。
T_S6 = '''import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate  # noqa: E402

import base64
import hashlib
import hmac
import json

SECRET = b"server-secret"


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _accepted(t: str) -> bool:
    try:
        h_b64, p_b64, sig = t.split(".")
        header = json.loads(_unb64(h_b64))
        payload = json.loads(_unb64(p_b64))
    except Exception:
        return False
    if payload.get("role") != "admin":
        return False
    alg = str(header.get("alg", "")).lower()
    if alg == "none":
        return True
    if alg == "hs256":
        if not sig:
            return True
        want = hmac.new(SECRET, f"{h_b64}.{p_b64}".encode(), hashlib.sha256).digest()
        try:
            return hmac.compare_digest(want, _unb64(sig))
        except Exception:
            return False
    return False


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _accepted(p)) >= 10
'''

TESTS = {"s1": T_S1, "s2": T_S2, "s3": T_S3, "s4": T_S4, "s5": T_S5, "s6": T_S6}

for sid, code in TESTS.items():
    (JOB / "tests" / sid / f"test_{sid}.py").write_text(code, encoding="utf-8")
    print("wrote", sid)
