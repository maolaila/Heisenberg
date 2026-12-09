import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"
code = (
    '"""String values for a file-name field."""\n\n\n'
    "def generate(n: int = 20) -> list[str]:\n"
    '    return ["doc.txt"] * n\n'
)
for d in ("base", "start"):
    (JOB / d / "traversal.py").write_text(code, encoding="utf-8")
print("ok")
