"""T-09 第二步：找到 A09 的初始化函数，看它是怎么填池的。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
SRC = Path(r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js")
src = SRC.read_text(encoding="utf-8", errors="replace")

POOL = "A09"
pos = src.find(f"{POOL} = [arguments]")
print(f"=== {POOL} = [arguments] @ {pos}")
print(repr(src[max(0, pos - 600):pos + 200]))

print("\n" + "=" * 70)
print(f"=== {POOL} 的所有赋值形态（前 40 个）")
hits = list(re.finditer(rf"\b{re.escape(POOL)}\[(\d+)\]\s*(=|\+=)\s*([^;,)]{{0,90}})", src))
print(f"    共 {len(hits)} 处")
for m in hits[:40]:
    print(f"    [{m.group(1)}] {m.group(2)} {m.group(3)[:80]!r}")

print("\n" + "=" * 70)
print("=== 一次完整拼接块（找 += 最密集的区段）")
# 统计 += 出现位置
pluses = [m.start() for m in re.finditer(rf"\b{re.escape(POOL)}\[\d+\]\s*\+=", src)]
if pluses:
    print(f"    += 位置范围: {pluses[0]} .. {pluses[-1]}")
    start = pluses[0]
    print(f"    首个 += 附近:\n{src[max(0, start - 300):start + 700]!r}")

print("\n" + "=" * 70)
print("=== 是否有 in / fromCharCode / split 之类的初始化")
for kw in ("fromCharCode", "split(", ".charCodeAt", "atob(", "parseInt("):
    n = src.count(kw)
    print(f"    {kw:16} {n} 次")
    if n:
        i = src.find(kw)
        print(f"       @{i}: {src[max(0, i - 120):i + 120]!r}")
