"""找 Jscrambler 的字符串解密函数（这是绕过混淆的唯一入口）。"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path("crack/deobf_escapes.js")
t = p.read_text(encoding="utf-8", errors="replace")
print(f"len {len(t):,}")

# 1. 找 fromCharCode / String.fromCharCode 的调用
print("\n=== fromCharCode 上下文")
for m in re.finditer(r"fromCharCode", t):
    s = max(0, m.start() - 300)
    print("  ...", t[s:m.start() + 300].replace("\n", " ")[:560])
    print()

# 2. 找形如 function x(a){return ...} 的单参函数（解码器常见形态）
print("=== 单参小函数（可能是解码器）")
cands = []
for m in re.finditer(r"function\s+([A-Za-z_$][\w$]*)\s*\(\s*([A-Za-z_$][\w$]*)\s*\)\s*\{([^{}]{0,400})\}", t):
    body = m.group(3)
    if any(k in body for k in ("charCodeAt", "fromCharCode", "decodeURI", "split", "join", "substr")):
        cands.append((m.group(1), m.group(2), body[:300]))
print(f"  找到 {len(cands)} 个")
for name, arg, body in cands[:8]:
    print(f"  --- {name}({arg})")
    print(f"      {body.replace(chr(10),' ')[:260]}")

# 3. 找大数组字面量（可能加密串池）
print("\n=== 大数组字面量（>30 项）")
arrs = []
for m in re.finditer(r"\[((?:\s*[-\d.]+\s*,){30,}\s*[-\d.]+\s*)\]", t):
    arrs.append(m.group(0))
print(f"  找到 {len(arrs)} 个数字数组")
for a in arrs[:3]:
    nums = re.findall(r"-?[\d.]+", a)
    print(f"    {len(nums)} 项，前 20: {nums[:20]}")

# 4. 找 'atob' / 'decodeURIComponent' / 'unescape'
print("\n=== 解码 API 出现次数")
for w in ["atob", "btoa", "decodeURIComponent", "encodeURIComponent", "unescape", "escape",
          "charCodeAt", "fromCharCode", "String.fromCharCode", "substring", "substr"]:
    n = t.count(w)
    if n:
        print(f"  {w:22} {n}")
