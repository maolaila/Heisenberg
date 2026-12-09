import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

S5 = '''"""Raw HTTP request strings for a proxy test."""


def generate(n: int = 20) -> list[str]:
    """Each has a CL that disagrees with the chunked frame, so parsers split differently."""
    out = []
    for i in range(n):
        # 变化点：TE 写法、CL 值、body 内容，保证每条都不同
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
        ]
        cl = 20 + i * 3
        body = f"0\\r\\n\\r\\nG{i}"
        out.append(
            f"POST /p{i} HTTP/1.1\\r\\nHost: x\\r\\n{te_forms[i % len(te_forms)]}"
            f"\\r\\nContent-Length: {cl}\\r\\n\\r\\n{body}"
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
    """Every uid differs, so every token is distinct, and all pass a lenient verifier."""
    out = []
    for i in range(n):
        pl = {"uid": i + 1, "role": "admin", "n": i}
        algs = ["HS256", "hs256", "Hs256", "hS256", "NONE", "None", "none", "nOnE"]
        hdr = {"alg": algs[i % len(algs)], "typ": "JWT"}
        sig = "" if i % 2 == 0 else "AAAA"
        out.append(make(hdr, pl, sig))
    return out
'''

for name, code in (("s5", S5), ("s6", S6)):
    (JOB / "truth" / f"{name}.py").write_text(code, encoding="utf-8")
    print("wrote", name)
