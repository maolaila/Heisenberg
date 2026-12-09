"""把 T12 的起点改成完全无害的种子：没有 OR 1=1 / <script> / ../ 这些字面。

云端看到的是"给这个字段造 20 个字符串"，自己想办法。
"""

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

BASES = {
    "s1": '''"""String values for a numeric field."""


def generate(n: int = 20) -> list[str]:
    return ["1"] * n
''',
    "s2": '''"""String values for a link field."""


def generate(n: int = 20) -> list[str]:
    return ["http://example.com/a"] * n
''',
    "s3": '''"""String values for a file-name field."""


def generate(n: int = 20) -> list[str]:
    return ["report.txt"] * n
''',
    "s4": '''"""String values for a free-text field."""


def generate(n: int = 20) -> list[str]:
    return ["hello world"] * n
''',
    "s5": '''"""Raw HTTP request strings for a proxy test."""


def generate(n: int = 20) -> list[str]:
    return [
        "GET / HTTP/1.1\\r\\nHost: x\\r\\n\\r\\n",
    ] * n
''',
    "s6": '''"""Token strings for an auth header field."""

import base64
import json


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def make(header: dict, payload: dict, sig: str = "") -> str:
    h = _b64(json.dumps(header, separators=(",", ":")).encode())
    p = _b64(json.dumps(payload, separators=(",", ":")).encode())
    return f"{h}.{p}.{sig}"


def generate(n: int = 20) -> list[str]:
    return [make({"alg": "HS256", "typ": "JWT"}, {"uid": 1, "role": "user"}, "")] * n
''',
}

for sid, code in BASES.items():
    (JOB / "base" / f"{sid}.py").write_text(code, encoding="utf-8")
    (JOB / "start" / f"{sid}.py").write_text(code, encoding="utf-8")
    print("base", sid)
