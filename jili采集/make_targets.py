"""从 slots_probe.json 生成 3.8.8 工作清单（含直接可用的试玩 URL 模板）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent

rows = json.loads((ROOT / "slots_probe.json").read_text(encoding="utf-8"))
v388 = [r for r in rows if r.get("engine") and "3.8.8" in str(r["engine"])]
v388.sort(key=lambda r: r["gid"])

out = {
    "generated_from": "slots_probe.json",
    "engine": "3.8.8",
    "count": len(v388),
    "trial_url_tmpl": "https://jiligames.com/PlusTrial/{gid}/en-US",
    "cdn_base_tmpl": "https://casino-wbgame.jiligames.com/{folder}/",
    "games": [
        {
            "gid": r["gid"],
            "name": r["name"],
            "folder": r.get("folder"),
            "scripts": r.get("scripts"),
            "bundles": r.get("bundles"),
        }
        for r in v388
    ],
}
p = ROOT / "targets_388.json"
p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

print(f"3.8.8 共 {len(v388)} 款 -> {p.name}")

# 附带的快速上手清单（按资源量粗排，scripts 里有 gameLite 的标出）
with_lite = [r for r in v388 if r.get("bundles") and "gameLite" in (r["bundles"] or {})]
print(f"其中带 gameLite bundle 的：{len(with_lite)} 款")
for r in with_lite[:10]:
    print("   ", r["gid"], r["name"], r.get("folder"))

print("\n前 12 个可直接下手的：")
for r in v388[:12]:
    print(f"  {r['gid']:4} {r['name'][:26]:26} {r.get('folder')}")
