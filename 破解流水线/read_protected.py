import json
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
P = Path(r"D:\gamehub-calc\vendor-capture\jili\protected.json")
data = json.loads(P.read_text(encoding="utf-8"))

print(f"总条目 {len(data)}")
print("\n=== kind 分布")
for k, v in Counter(d.get("kind", "?") for d in data).most_common():
    print(f"  {k:28} {v}")

print("\n=== why 分布（前 6）")
for k, v in Counter((d.get("why") or "")[:60] for d in data).most_common(6):
    print(f"  {v:>4}  {k}")

print("\n=== heibaoBuild 有/无")
print("  has=True:", sum(1 for d in data if (d.get("heibaoBuild") or {}).get("has")))
print("  MB 合计:", round(sum((d.get("heibaoBuild") or {}).get("MB", 0) for d in data), 1))

print("\n=== 全部条目（gid / name / 有无 heibaoBuild / MB）")
rows = []
for d in sorted(data, key=lambda x: x.get("gid", 0)):
    hb = d.get("heibaoBuild") or {}
    rows.append({
        "gid": d.get("gid"),
        "name": d.get("name"),
        "kind": d.get("kind"),
        "has_hb": bool(hb.get("has")),
        "mb": hb.get("MB", 0),
        "items": hb.get("items", 0),
        "engine": hb.get("engine", ""),
    })
for r in rows[:140]:
    print(f"  {r['gid']:>4}  {str(r['name'])[:30]:30} hb={str(r['has_hb']):5} "
          f"{r['mb']:>6} MB  items={r['items']:<5} {r['engine']}")

out = Path(r"D:\work-jobs\bxs\code\破解流水线\re_out\protected_list.json")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"\n-> {out}")
print(f"\n合计 {sum(r['mb'] for r in rows):.1f} MB（heibaoBuild MB 之和）")
