import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
d = Path(sys.argv[1] if len(sys.argv) > 1 else "cap709")
reqs = json.loads((d / "requests.json").read_text(encoding="utf-8"))
resps = {r["url"]: r for r in json.loads((d / "responses.json").read_text(encoding="utf-8"))}
print(f"请求 {len(reqs)} 条\n")
for r in reqs:
    st = resps.get(r["url"], {}).get("status", "")
    ln = resps.get(r["url"], {}).get("len", "")
    u = r["url"]
    if "googletag" in u or "google-analytics" in u:
        continue
    print(f"  {str(st):4} {str(ln):>8}  {u[:150]}")
