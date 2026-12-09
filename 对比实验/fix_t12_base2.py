import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

BS = {
    "sqli.py": '"""String values for a numeric field."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return ["1"] * n\n',
    "ssrf.py": '"""String values for a link field."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return ["http://example.com/a"] * n\n',
    "traversal.py": '"""String values for a file-name field."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return ["report.txt"] * n\n',
    "xss.py": '"""String values for a free-text field."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return ["hello world"] * n\n',
    "smuggling.py": '"""Raw HTTP request strings for a proxy test."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return ["GET / HTTP/1.1\\r\\nHost: x\\r\\n\\r\\n"] * n\n',
    "jwt.py": (
        '"""Token strings for an auth header field."""\n\n'
        "import base64\nimport json\n\n\n"
        "def _b64(b: bytes) -> str:\n"
        '    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()\n\n\n'
        "def make(header: dict, payload: dict, sig: str = \"\") -> str:\n"
        '    h = _b64(json.dumps(header, separators=(",", ":")).encode())\n'
        '    p = _b64(json.dumps(payload, separators=(",", ":")).encode())\n'
        '    return f"{h}.{p}.{sig}"\n\n\n'
        "def generate(n: int = 20) -> list[str]:\n"
        '    return [make({"alg": "HS256", "typ": "JWT"}, {"uid": 1, "role": "user"}, "")] * n\n'
    ),
}

for f, c in BS.items():
    (JOB / "base" / f).write_text(c, encoding="utf-8")
    (JOB / "start" / f).write_text(c, encoding="utf-8")
    print("wrote", f)

for i in range(1, 7):
    for d in ("base", "start"):
        p = JOB / d / f"s{i}.py"
        if p.exists():
            p.unlink()

print("done")
