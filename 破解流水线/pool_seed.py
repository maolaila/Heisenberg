"""T-09 第三步：A09 的基础字符从哪里来（池的种子）。

现象：
  A09[n] = 'str'  只有 3 次
  A09[n] += A09[m]  841 次
  => 说明 A09 的元素本身是**单字符**，在别处初始化。
  
找：A09 是否由 arguments 传入？还是由字符串 split？
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
SRC = Path(r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js")
src = SRC.read_text(encoding="utf-8", errors="replace")

print("=== 1. A09 的所有出现（前 5 处，含上下文）")
for i, m in enumerate(re.finditer(r"\bA09\b", src)):
    if i >= 5:
        break
    s = m.start()
    print(f"\n  [{i}] @{s}")
    print("   ", repr(src[max(0, s - 250):s + 250]))

print("\n" + "=" * 70)
print("=== 2. 是否有 A09 作为函数参数被传入")
for m in re.finditer(r"function\s*\(([^)]{0,120})\)", src):
    args = m.group(1)
    if "A09" in args:
        print(f"    @{m.start()}: function({args})")

print("\n" + "=" * 70)
print("=== 3. 是否有 X=A09 / A09=X 的赋值（池转移）")
for m in re.finditer(r"\bA09\s*=\s*([^;]{0,80})", src):
    print(f"    @{m.start()}: A09 = {m.group(1)[:80]!r}")

print("\n" + "=" * 70)
print("=== 4. 是否有 A09.push / A09.split / A09.concat")
for kw in ("A09.push", "A09.split", "A09.concat", "A09=" , "A09 ="):
    n = src.count(kw)
    if n:
        print(f"    {kw!r}: {n}")
        i = src.find(kw)
        print(f"       @{i}: {src[max(0,i-100):i+150]!r}")

print("\n" + "=" * 70)
print("=== 5. 数字索引的最大值（池大小）")
idxs = [int(m.group(1)) for m in re.finditer(r"\bA09\[(\d+)\]", src)]
if idxs:
    print(f"    索引范围 {min(idxs)} .. {max(idxs)}  共 {len(set(idxs))} 个不同索引")

print("\n" + "=" * 70)
print("=== 6. 上下文里的 switch 是否是取池函数")
# 找 A09 前后最近的 switch 起点
first = src.find("A09")
sw = src.rfind("switch", 0, first)
if sw > 0:
    print(f"    A09 之前最近的 switch @{sw}:")
    print("   ", repr(src[sw:sw + 400]))
