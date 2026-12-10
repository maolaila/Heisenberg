import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
BASE = Path(r"D:\gamehub-calc\vendor-capture\jili")
DELIVER = Path(r"D:\work-jobs\bxs\deliver")

d = DELIVER / "0000_gid0"
if not d.exists():
    print("没有 gid0 目录")
    sys.exit(0)

txt = (d / "original.sha256").read_text(encoding="utf-8")
print("=== original.sha256")
print(txt)

m = re.search(r"sha256: ([0-9a-f]+)", txt)
if not m:
    sys.exit(0)
sha = m.group(1)
print(f"\n目标 sha: {sha}")

print("\n=== 在 manifest 里搜")
prot = json.loads((BASE / "protected.json").read_text(encoding="utf-8"))
found = []
for d2 in prot:
    gid = d2["gid"]
    for sub in ("full", "full-heibao", "client-en"):
        mp = BASE / "games" / str(gid) / sub / "manifest.jsonl"
        if not mp.exists():
            continue
        for line in mp.read_text(encoding="utf-8", errors="replace").splitlines():
            if sha in line:
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if obj.get("sha256") == sha:
                    found.append((gid, d2["name"], obj.get("u")))
                    break
for f in found[:3]:
    print(f"  gid={f[0]}  {f[1]}  {f[2]}")

if not found:
    print("  未找到（可能来自 games/ 之外的路径）")
    # 直接全盘搜
    print("\n=== 全盘搜 manifest（可能很慢，只扫 protected 的 gid）")
