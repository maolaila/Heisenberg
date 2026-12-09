import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path("pkg100/pack_07d2d8fc5.json")
raw = p.read_text(encoding="utf-8", errors="replace")
print("raw len:", len(raw))
print("head:", raw[:300].replace("\n", " "))
print()

try:
    d = json.loads(raw)
    print("json ok, type:", type(d))
    if isinstance(d, dict):
        print("keys:", list(d)[:10])
        for k, v in list(d.items())[:5]:
            print(f"  {k}: {type(v).__name__} {len(v) if hasattr(v,'__len__') else ''}")
    elif isinstance(d, list):
        print("list len:", len(d))
        print("first type:", type(d[0]).__name__)
except Exception as e:
    print("not plain json:", e)

# 找脚本痕迹
for w in ["LicenseSetting", "getGameLicenseVersion", "checkSwitchOn",
          "jscrambler", "System.register", "_RF.push", "Annin"]:
    n = raw.count(w)
    if n:
        print(f"  {w:26} {n}")
