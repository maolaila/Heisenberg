"""盘点本机所有 Jscrambler 样本，看能不能做"跨包通用"验证。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(r"C:\Heisenberg\jili采集")


def detect_kind(src: str) -> dict:
    switch = len(re.findall(r"\bswitch\s*\(", src))
    cases = len(re.findall(r"\bcase\s+\d+\s*:", src))
    uni = len(re.findall(r"\\u[0-9a-fA-F]{4}", src))
    hexe = len(re.findall(r"\\x[0-9a-fA-F]{2}", src))
    argpool = len(re.findall(r"=\s*\[arguments\]", src))
    kind = "?"
    if cases > 100 and switch > 50:
        kind = "jscrambler"
    elif cases > 10:
        kind = "flat-lite"
    elif argpool and uni > 50:
        kind = "jscrambler-alt"
    elif switch == 0 and cases == 0:
        kind = "plain"
    return {"switch": switch, "case": cases, "uni": uni, "hex": hexe,
            "argpool": argpool, "kind": kind}


rows = []
for p in sorted(ROOT.rglob("*.js")):
    if "node_modules" in str(p) or p.name.endswith((".s1safe.js", ".s1str.js")):
        continue
    try:
        sz = p.stat().st_size
        if sz < 50000:
            continue
        src = p.read_text(encoding="utf-8", errors="replace")
    except Exception:
        continue
    d = detect_kind(src)
    rows.append((p, sz, d))

print(f"{'文件':52} {'大小':>9} {'kind':14} sw    case  uni   argpool")
print("-" * 110)
for p, sz, d in sorted(rows, key=lambda x: -x[1]):
    rel = str(p.relative_to(ROOT))
    print(f"{rel[:52]:52} {sz:>9,} {d['kind']:14} {d['switch']:<5} "
          f"{d['case']:<5} {d['uni']:<5} {d['argpool']}")

print(f"\n总计 {len(rows)} 个 >50KB 的 js")
js = [r for r in rows if r[2]["kind"].startswith("jscrambler")]
print(f"其中 jscrambler 类 {len(js)} 个：")
for p, sz, d in js:
    print(f"  {str(p.relative_to(ROOT))[:70]:70} {sz:>9,}")
