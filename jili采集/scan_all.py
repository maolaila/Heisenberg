import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
root = Path(".")

WORDS = [
    "jscrambler", "SendJscramblerLog", "opusAudio", "audioPool", "opus",
    "poison", "guardian", "guardians", "checkHost", "selfDefend", "tamper",
    "integrity", "license", "LicenseSetting", "ssoKey", "hostname",
    "domain_platform", "debugger", "webdriver", "eval(", "Function(",
    "atob", "fromCharCode",
]

files = [p for p in root.rglob("*") if p.is_file() and p.suffix in (".js", ".json", ".html")]
files = [p for p in files if not p.name.startswith("scan") and p.name not in ("result.json",)]

print(f"扫描 {len(files)} 个文件\n")
for p in sorted(files):
    try:
        t = p.read_text(encoding="utf-8", errors="replace")
    except Exception:
        continue
    hits = {w: t.lower().count(w.lower()) for w in WORDS if t.lower().count(w.lower())}
    if hits:
        print(f"=== {p}  ({len(t)} chars)")
        for w, n in sorted(hits.items(), key=lambda x: -x[1]):
            print(f"    {w:20} {n}")
