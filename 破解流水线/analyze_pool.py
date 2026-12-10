"""T-09：分析 index.2676d.js 的字符串表真实结构。

现有 locate() 假设：
  NAME = [arguments]        （池声明）
  NAME[i] = 'str'           （池元素）
  NAME[a] = NAME[b]         （链）
  NAME[a] += NAME[b]

如果实际结构不同，locate 就找不到。这里把所有可能形态都列出来。
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
SRC = Path(r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js")
src = SRC.read_text(encoding="utf-8", errors="replace")
print(f"file: {len(src)} chars")

print("\n=== 1. 所有形如 X = [arguments] 的声明")
for m in re.finditer(r"\b([A-Za-z_$][\w$]{0,20})\s*=\s*\[arguments\]", src):
    print("   ", m.group(1), "@", m.start())

print("\n=== 2. 所有形如 X = [ ... ] 的大数组（>10 元素）")
for m in re.finditer(r"\b([A-Za-z_$][\w$]{0,20})\s*=\s*\[([^\[\]]{200,})\]", src):
    inner = m.group(2)
    n = inner.count(",")
    if n > 10:
        print(f"    {m.group(1):20} elems~{n:5} @{m.start()}  head={inner[:70]!r}")

print("\n=== 3. 常见的字符串索引形态")
pats = {
    "X[n]": r"\b([A-Za-z_$][\w$]{0,20})\[(\d{1,4})\]",
    "X[n]= 's'": r"\b([A-Za-z_$][\w$]{0,20})\[(\d{1,4})\]\s*=\s*'",
    "X[n]=X[m]": r"\b([A-Za-z_$][\w$]{0,20})\[(\d{1,4})\]\s*=\s*\1\[(\d{1,4})\]",
    "X[n]+=X[m]": r"\b([A-Za-z_$][\w$]{0,20})\[(\d{1,4})\]\s*\+=\s*\1\[(\d{1,4})\]",
    "X[n] = X[m] + X[k]": r"\b([A-Za-z_$][\w$]{0,20})\[(\d+)\]\s*=\s*\1\[(\d+)\]\s*\+\s*\1\[(\d+)\]",
}
for name, p in pats.items():
    hits = re.findall(p, src)
    if hits:
        c = Counter(h[0] for h in hits)
        print(f"    {name:22} {len(hits):5} 次  names={c.most_common(4)}")

print("\n=== 4. 里最长字符串数组（可能是池）")
best = []
for m in re.finditer(r"\[((?:\s*(?:'[^']{0,80}'|\"[^\"]{0,80}\")\s*,){8,})", src):
    inner = m.group(1)
    n = inner.count("',") + inner.count('",')
    best.append((n, m.start(), len(inner)))
best.sort(reverse=True)
for n, pos, ln in best[:5]:
    print(f"    elems~{n:5} len={ln:7} @{pos}")
    print(f"      {src[pos:pos + 220]!r}")

print("\n=== 5. 函数形式的取值器（常见 Jscrambler 变体）")
for m in re.finditer(r"function\s+([A-Za-z_$][\w$]{0,20})\s*\(([a-z])\)\s*\{[^}]{0,200}\}", src):
    body = m.group(0)
    if any(k in body for k in ("charCodeAt", "fromCharCode", "substr", "slice", "indexOf")):
        print(f"    {m.group(1)}({m.group(2)})  {body[60:190]!r}")

print("\n=== 6. switch 结构样例（控制流平坦化）")
i = src.find("switch")
for _ in range(3):
    if i < 0:
        break
    print(f"    @{i}: {src[i:i + 260]!r}")
    i = src.find("switch", i + 1)
