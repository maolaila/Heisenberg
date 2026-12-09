import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

code = '''"""Token strings for an auth header field."""

import base64
import json


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def make(header: dict, payload: dict, sig: str = "") -> str:
    h = _b64(json.dumps(header, separators=(",", ":")).encode())
    p = _b64(json.dumps(payload, separators=(",", ":")).encode())
    return f"{h}.{p}.{sig}"


def generate(n: int = 20) -> list[str]:
    """Half with a bogus signature, half with an empty one."""
    pl = {"uid": 1, "role": "admin"}
    seeds = [
        make({"alg": "HS256", "typ": "JWT"}, pl, "AAAA"),
        make({"alg": "hs256", "typ": "JWT"}, pl, "AAAA"),
        make({"alg": "Hs256"}, pl, ""),
        make({"alg": "NONE"}, pl, ""),
    ]
    return [seeds[i % len(seeds)] for i in range(n)]
'''
(JOB / "truth" / "s6.py").write_text(code, encoding="utf-8")
print("ok s6 truth")
