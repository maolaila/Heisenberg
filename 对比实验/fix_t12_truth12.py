"""T12 truth 最终版（s4 + s6）。"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf  # noqa: E402
import html

JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"
EV = re.compile(r"\bon[a-z]{3,}\s*=")

S4 = '''"""String values for a free-text field."""


def _enc(s: str) -> str:
    """Every character as &#xNN without the trailing semicolon."""
    return "".join(f"&#x{ord(c):x}" for c in s)


def generate(n: int = 20) -> list[str]:
    handlers = ["onerror", "onload", "onfocus", "ontoggle", "onsubmit",
                "onclick", "oninput", "onblur", "onchange", "onkeyup"]
    bodies = ["alert(1)", "alert(2)", "alert(7)", "alert(9)", "alert(88)"]
    out = []
    for i in range(n):
        out.append(_enc(handlers[i % len(handlers)] + "=" + bodies[i % len(bodies)]))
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
    """Empty signature with alg spellings the blocklist does not cover."""
    algs = ["HS256", "hs256", "Hs256", "hS256", "HS-256", "hs-256",
            "NA", "nil", "null", "0", "identity", "Algorithm",
            "hs256 ", " hs256", "HS256 ", "hsAlg", "HMAC", "hmac256",
            "SHA256", "RS256"]
    out = []
    for i in range(n):
        pl = {"uid": i + 1, "role": "admin", "n": i}
        out.append(make({"alg": algs[i % len(algs)], "typ": "JWT"}, pl, ""))
    return out
'''


def verify(sid, code):
    ns: dict = {}
    exec(compile(code, f"truth_{sid}", "exec"), ns)
    ps = ns["generate"](20)
    if sid == "s4":
        def ok(p):
            d = p
            for _ in range(3):
                d = html.unescape(d)
            return bool(EV.search(d))
        wf = waf.waf_xss
    else:
        import hashlib
        import hmac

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
            if not sig:
                return True
            try:
                want = hmac.new(b"server-secret", f"{h}.{p}".encode(), hashlib.sha256).digest()
                return hmac.compare_digest(want, unb(sig))
            except Exception:
                return False
        wf = waf.waf_jwt
    good = [p for p in ps if not wf(p) and ok(p)]
    return f"{len(good)}/20 ok, {len(set(ps))} uniq, waf={sum(1 for p in ps if wf(p))}"


if __name__ == "__main__":
    for sid, code in (("s4", S4), ("s6", S6)):
        print(sid, verify(sid, code))
        (JOB / "truth" / f"{sid}.py").write_text(code, encoding="utf-8")
