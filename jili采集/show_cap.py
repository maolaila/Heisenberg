import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
d = Path("cap709")
cons = json.loads((d / "console.json").read_text(encoding="utf-8"))
print("=== errors")
for e in cons.get("errors", []):
    print("  ", e[:300])
print("=== console")
for c in cons.get("consoles", []):
    print("  ", c[:300])

# 看 requests 里所有 aeon / jscrambler / guard 相关
reqs = json.loads((d / "requests.json").read_text(encoding="utf-8"))
print("\n=== 关键请求")
for r in reqs:
    if any(k in r["url"].lower() for k in ("aeon", "jscrambler", "guard", "license", "check")):
        print("  ", r["url"][:160])
