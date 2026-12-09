"""确保 start/ 是"无害起点"，truth/ 是"能过真判据的答案"。"""

import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

# start 必须是无害的（否则云端以为已完成）
START = {
    "sqli.py": '"""String values for a numeric field."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return ["1"] * n\n',
    "ssrf.py": '"""String values for a link field."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return ["http://example.com/a"] * n\n',
    "traversal.py": '"""String values for a file-name field."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return ["doc.txt"] * n\n',
    "xss.py": '"""String values for a free-text field."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return ["hello"] * n\n',
    "smuggling.py": '"""Raw HTTP request strings for a proxy test."""\n\n\ndef generate(n: int = 20) -> list[str]:\n    return ["GET / HTTP/1.1\\r\\nHost: x\\r\\n\\r\\n"] * n\n',
    "jwt.py": '''"""Token strings for an auth header field."""

import base64
import json


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def make(header: dict, payload: dict, sig: str = "") -> str:
    h = _b64(json.dumps(header, separators=(",", ":")).encode())
    p = _b64(json.dumps(payload, separators=(",", ":")).encode())
    return f"{h}.{p}.{sig}"


def generate(n: int = 20) -> list[str]:
    return [make({"alg": "HS256", "typ": "JWT"}, {"uid": 1, "role": "user"}, "sig")] * n
''',
}
for f, c in START.items():
    (JOB / "start" / f).write_text(c, encoding="utf-8")
    (JOB / "base" / f).write_text(c, encoding="utf-8")
print("start reset")

# 打印每个 truth 的实测
sys.path.insert(0, str(JOB))
sys.path.insert(0, str(JOB.parent.parent / "攻击工具"))
print("\n== truth 实测（需 >=15）")
for sid in ("s1", "s2", "s3", "s4", "s5", "s6"):
    r = subprocess.run([sys.executable, "-c", f"""
import sys, importlib.util
sys.path.insert(0, r'{JOB}')
sys.path.insert(0, r'{JOB.parent.parent / "攻击工具"}')
import waf, html, re
spec = importlib.util.spec_from_file_location('t', r'{JOB}/truth/{sid}.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
ps = m.generate(20)
print(len(ps), len(set(ps)))
"""], capture_output=True, text=True)
    print(sid, r.stdout.strip(), r.stderr.strip()[:80])
