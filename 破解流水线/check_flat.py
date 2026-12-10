"""检查展平效果：对比前后，找出未覆盖的 case 原因。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, "C:/Heisenberg/破解流水线")
sys.stdout.reconfigure(encoding="utf-8")
from deflatten import FLAT_RE, flatten_block

src = Path(r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js").read_text(
    encoding="utf-8", errors="replace")
flat = Path(r"C:\Heisenberg\破解流水线\re_out\index.2676d.deflat.js").read_text(
    encoding="utf-8", errors="replace")

print("=== 前后对比")
print(f"  原文件 {len(src)} chars, {src.count('case ')} 个 case")
print(f"  展平后 {len(flat)} chars, {flat.count('case ')} 个 case")
print(f"  switch 数: {src.count('switch')} -> {flat.count('switch')}")
print(f"  for(;X!==N;) 数: {len(FLAT_RE.findall(src))} -> {len(FLAT_RE.findall(flat))}")

print("\n=== 未完全覆盖的块（条件分支导致）")
for m in FLAT_RE.finditer(src):
    b = flatten_block(src, m)
    missed = set(b.cases) - set(b.order)
    if missed:
        print(f"  {b.state}: visited={len(b.order)}/{len(b.cases)}  "
              f"missed={sorted(missed)[:6]}")

print("\n=== 看一个条件分支的实际写法")
for m in FLAT_RE.finditer(src):
    if m.group(1) != "d9":
        continue
    b = flatten_block(src, m)
    for c in b.order:
        code = b.cases[c]
        if "?" in code:
            print(f"  case {c}: {code[:300]}")
    break

print("\n=== 展平后的代码片段（找 a2Q 原位置）")
i = flat.find("A09[7]=")
if i > 0:
    print(flat[max(0, i - 300):i + 700])
