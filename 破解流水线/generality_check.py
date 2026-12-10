"""通用性验证：对全部 S2_pool_flat 样本跑 autocrack（纯规则，不调 LLM）。

判据：每个样本都要
  - 语法 PASS
  - 状态机降 >= 90%
  - 池引用降 >= 80%
  - cleanliness >= 70 (clean)

输出汇总表 + 每样本独立日志。
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
INV = HERE / "re_out" / "sample_inventory.json"
sys.path.insert(0, str(HERE))

inv = json.loads(INV.read_text(encoding="utf-8"))
targets = [r for r in inv["rows"] if r["shape"].startswith("S2_")]
print(f"待测 {len(targets)} 个 S2 样本\n")

rows = []
for i, t in enumerate(targets):
    p = Path(t["path"])
    print(f"\n{'='*78}")
    print(f"[{i+1}/{len(targets)}] {p.name}  {t['size']:,} chars")
    print(f"  path: {p}")
    t0 = time.time()
    try:
        r = subprocess.run(
            [sys.executable, str(HERE / "autocrack.py"), str(p), "--no-llm"],
            capture_output=True, text=True, timeout=1200,
            encoding="utf-8", errors="replace", cwd=str(HERE))
        out = (r.stdout or "") + (r.stderr or "")
        rc = r.returncode
    except subprocess.TimeoutExpired:
        out, rc = "TIMEOUT", -9
    el = time.time() - t0

    # 从输出里抽关键行
    def grab(pat):
        import re
        m = re.search(pat, out)
        return m.group(1) if m else ""

    lines = [ln for ln in out.splitlines()
             if any(k in ln for k in ("[raw]", "[detect]", "[inline]",
                                      "[deflatten]", "[cleanliness]",
                                      "[selfcheck]", "==="))]
    for ln in lines:
        print("   ", ln.strip()[:120])

    rows.append({
        "hash": t["hash"], "path": str(p), "size": t["size"],
        "rc": rc, "elapsed": round(el, 1),
        "raw": grab(r"\[raw\] (.+)"),
        "detect": grab(r"\[detect\] shape=(\S+)"),
        "deflatten": grab(r"\[deflatten\] (.+)"),
        "cleanliness": grab(r"\[cleanliness\] ([\d.]+) (\w+)"),
        "selfcheck": "PASS" if "[selfcheck] PASS" in out else
                     ("FAIL" if "[selfcheck] FAIL" in out else "?"),
        "log_tail": out[-1500:],
    })

print(f"\n{'='*78}")
print(f"{'#':>3} {'大小':>11} {'耗时':>7} {'状态机':>16} {'干净度':>10} {'自检':>6}  文件")
print("-" * 108)
for i, r in enumerate(rows):
    print(f"{i+1:>3} {r['size']:>11,} {r['elapsed']:>6.0f}s "
          f"{r['deflatten'][:16]:>16} {r['cleanliness'][:10]:>10} "
          f"{r['selfcheck']:>6}  {Path(r['path']).name[:36]}")

ok = sum(1 for r in rows if r["selfcheck"] == "PASS")
print(f"\n自检通过 {ok}/{len(rows)}")

(HERE / "re_out" / "generality_check.json").write_text(
    json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
print("-> re_out/generality_check.json")
