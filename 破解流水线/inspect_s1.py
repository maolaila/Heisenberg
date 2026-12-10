"""S1 包的平坦化到底长什么样？为什么 flat_for/flat_while = 0 但 case 很多？"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(r"C:\Heisenberg\jili采集")
p = next(ROOT.rglob("_virtual_cc-DEJgMPiz.js"))

src = p.read_text(encoding="utf-8", errors="replace")
print(f"{p.name}  {len(src):,}")

# 找第一个 switch 的完整上下文
i = src.find("switch")
print(f"\n=== 第一个 switch @{i}")
print(src[max(0, i - 500):i + 900])

# 统计 switch 的形态
print("\n=== switch 的各种前置写法")
pats = {
    "for(;;)": r"for\s*\(\s*;\s*;\s*\)",
    "while(1)": r"while\s*\(\s*(?:1|true)\s*\)",
    "do{...}while": r"do\s*\{",
    "switch(x)": r"switch\s*\(",
    "label:switch": r"[A-Za-z_$][\w$]*\s*:\s*\{?\s*switch",
}
for k, pat in pats.items():
    print(f"  {k:16} {len(re.findall(pat, src))}")

# 看 case 的密度：case 附近的代码长度
cases = [m.start() for m in re.finditer(r"\bcase\s+\d+\s*:", src)]
print(f"\n=== case 总数 {len(cases)}")
if len(cases) > 3:
    print(f"  平均间隔 {sum(cases[i+1]-cases[i] for i in range(min(50,len(cases)-1)))//50} chars")

# 找 case 所在的最近 switch
first_cases = cases[:3]
for cp in first_cases:
    sw = src.rfind("switch", 0, cp)
    print(f"\n  case@{cp}  <- 最近 switch@{sw}")
    print(f"    {src[max(0,sw-160):sw+200]!r}")

# 是否有 "case N: return" 形态（不是状态机，而是普通 switch）
print("\n=== case 后紧跟的语句类型")
after = re.findall(r"case\s+\d+\s*:\s*(.{0,12})", src)
from collections import Counter
print(" ", Counter(a.strip()[:8] for a in after).most_common(8))
