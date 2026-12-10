"""批大小扫描：找最快的 batch 配置。

变量：每批片数 (2/4/6/8/12) x 每批字符上限 (800/1400/2000)
指标：s/批、变量/批、变量/s、JSON 合法率

只跑固定 4 批以保证公平，用真实切片。
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import semantic_rename2 as sr2

SRC = Path(r"D:\work-jobs\bxs\code\破解流水线\re_out\index.2676d.s3.js")
src = SRC.read_text(encoding="utf-8", errors="replace")
clean = sr2.make_clean(src)
all_slices = sr2.find_slices(src, clean)
print(f"切片池 {len(all_slices)} 个")

CONFIGS = [
    (2, 800), (4, 800), (4, 1400), (6, 1400),
    (8, 1400), (8, 2000), (12, 2000),
]
TRIALS = 3          # 每配置跑 3 批，取均值

rows = []
for n_slices, max_chars in CONFIGS:
    groups = sr2.batch_slices(all_slices[:60], max_chars=max_chars,
                              max_slices=n_slices)
    used = groups[:TRIALS]
    t0 = time.time()
    named = 0
    okc = 0
    var_total = 0
    for g in used:
        var_total += sum(len(s.names) for s in g)
        res, el, note = sr2.rename_batch(g)
        if res:
            okc += 1
            named += sum(len(v) for v in res.values())
    el = time.time() - t0
    per = el / max(1, len(used))
    ns = sum(len(g) for g in used)
    cov = named / max(1, var_total)
    rows.append({
        "slices_per_batch": n_slices, "max_chars": max_chars,
        "batches": len(used), "slices": ns, "vars": var_total,
        "named": named, "coverage": round(cov, 3),
        "per_batch_s": round(per, 2),
        "vars_per_s": round(named / max(0.01, el), 2),
        "ok_batches": okc,
    })
    print(f"  片/批={n_slices:<3} 字符<={max_chars:<5} "
          f"批={len(used)} 片={ns:<3} 变量={var_total:<4} 命名={named:<4} "
          f"覆盖={cov:5.1%}  {per:5.1f}s/批  {named/max(0.01,el):5.2f}变量/s")

print()
best = max(rows, key=lambda r: (r["vars_per_s"], r["coverage"]))
print(f"最快: 片/批={best['slices_per_batch']} 字符<={best['max_chars']} "
      f"-> {best['vars_per_s']} 变量/s, 覆盖 {best['coverage']:.1%}")

(HERE / "re_out" / "batch_sweep.json").write_text(
    json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
print("-> re_out/batch_sweep.json")
