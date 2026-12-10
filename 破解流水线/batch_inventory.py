"""批量形态识别：把 calc 上所有 JILI 包过一遍 detect。

目的：搞清楚"多少个是真混淆、多少个只是业务代码"，
为"通用性验证"建立样本清单。

输出：sample_inventory.json
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from shape_detect import analyze

ROOTS = [
    Path(r"D:\work-jobs\bxs\code\jili采集"),
    Path(r"D:\gamehub-calc\vendor-capture\jili"),
    Path(r"D:\gamehub-calc\vendor-capture\pp-clean"),
    Path(r"D:\gamehub-calc\poison-check\deep"),
    Path(r"D:\gamehub-calc\pp-antipoison"),
]
MIN = 200_000

seen_hash: dict[str, Path] = {}
rows = []

for root in ROOTS:
    if not root.exists():
        continue
    for p in root.rglob("*.js"):
        try:
            if p.stat().st_size < MIN:
                continue
        except OSError:
            continue
        if p.name.endswith((".s1safe.js", ".s1str.js", ".deflat.js",
                            ".named.js", ".runnable.js", ".inline.js")):
            continue
        try:
            raw = p.read_bytes()
            h = hashlib.sha256(raw).hexdigest()[:16]
            if h in seen_hash:
                continue
            seen_hash[h] = p
            src = raw.decode("utf-8", "replace")
        except Exception:
            continue
        a = analyze(src)
        rows.append({
            "hash": h,
            "path": str(p),
            "size": len(src),
            "shape": a["shape"],
            "plain_probes": a["plain_probes"],
            "drivers": a["flat"]["drivers"],
            "avg_gap": a["flat"]["avg_case_gap"],
            "cases": a["flat"]["cases"],
            "pool_decl": a["pool_decl"],
            "pool_add": a["pool_add"],
            "esc_u": a["esc_u"],
            "esc_x": a["esc_x"],
            "needs": a["needs"],
        })

rows.sort(key=lambda r: (-r["size"]))

print(f"{'#':>3} {'大小':>11} {'形态':18} {'drv':>4} {'gap':>5} "
      f"{'pool':>5} {'esc':>5}  文件")
print("-" * 118)
for i, r in enumerate(rows):
    print(f"{i:>3} {r['size']:>11,} {r['shape']:18} {r['drivers']:>4} "
          f"{r['avg_gap']:>5} {r['pool_decl']:>5} {r['esc_u']+r['esc_x']:>5}  "
          f"{Path(r['path']).name[:44]}")

print(f"\n=== 形态分布")
for k, v in Counter(r["shape"] for r in rows).most_common():
    print(f"  {k:20} {v}")

print(f"\n=== 需要破解的（S2 / S3）")
need = [r for r in rows if r["shape"] in ("S2_pool_flat", "S3_flat_obfstring",
                                          "S2_pool_only")]
print(f"  共 {len(need)} 个，合计 {sum(r['size'] for r in need)/1048576:.1f} MB")
for r in need:
    print(f"  {r['shape']:18} {r['size']:>10,}  {Path(r['path']).name[:50]}")

out = HERE / "re_out" / "sample_inventory.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps({"total": len(rows), "rows": rows},
                          ensure_ascii=False, indent=1), encoding="utf-8")
print(f"\n-> {out}")
