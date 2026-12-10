"""T-13：分析 4 个 argpool=0 的包，它们的字符串池长什么样。

已知两种形态：
  A. `X = [arguments]` + `X[n]="str"` + `X[dst]+=X[src]`   （index.2676d.js）
  B. ???                                                   （其余 4 个）

目标：找出 B 的真实结构，让 locate 能自适应。
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(r"C:\Heisenberg\jili采集")

FILES = [
    "_virtual_cc-DEJgMPiz.js",
    "cc.34338.js",
    "index.js",
]

for name in FILES:
    p = next(ROOT.rglob(name), None)
    if not p:
        print(f"\n=== {name} 未找到")
        continue
    src = p.read_text(encoding="utf-8", errors="replace")
    print(f"\n{'=' * 78}\n=== {p.relative_to(ROOT)}  {len(src):,} chars")

    # 1. 大字符串数组
    print("\n[1] 大字符串数组（>15 元素）")
    found = 0
    for m in re.finditer(r"\[((?:\s*(?:'[^']{0,60}'|\"[^\"]{0,60}\"|\d{1,6})\s*,){15,})", src):
        inner = m.group(1)
        n = inner.count(",")
        if n > 15:
            print(f"    elems~{n:5} @{m.start()}  head={inner[:90]!r}")
            found += 1
            if found >= 3:
                break
    if not found:
        print("    （无）")

    # 2. 带引号字符串的分布
    print("\n[2] 引号字符串统计")
    sq = len(re.findall(r"'[^'\\]{1,40}'", src))
    dq = len(re.findall(r'"[^"\\]{1,40}"', src))
    print(f"    单引号 {sq}   双引号 {dq}")

    # 3. 常见"取字符串"的模式
    print("\n[3] 取字符串的候选模式")
    pats = {
        "X[n] 索引": r"\b([A-Za-z_$][\w$]{0,14})\[(\d{1,4})\]",
        "X.charAt": r"charAt\(",
        "X.substr": r"substr\(",
        "X.slice(": r"\.slice\(",
        "fromCharCode": r"fromCharCode",
        "atob": r"\batob\b",
        "decodeURIComponent": r"decodeURIComponent",
        "split('')": r"\.split\(\s*''\s*\)",
        "join('')": r"\.join\(\s*''\s*\)",
        "replace(\\u": r"\.replace\(",
    }
    for k, pat in pats.items():
        n = len(re.findall(pat, src))
        if n:
            print(f"    {k:22} {n}")

    # 4. 最常被索引的名字
    print("\n[4] 最常被 X[n] 索引的变量（前 6）")
    c = Counter(m.group(1) for m in re.finditer(r"\b([A-Za-z_$][\w$]{0,14})\[(\d{1,4})\]", src))
    for name_, n in c.most_common(6):
        print(f"    {name_:20} {n}")

    # 5. 是否有 "构造器函数 + 索引返回" 的形态
    print("\n[5] function(){...return X[n]} 形态")
    hits = re.findall(r"function\s*\([^)]{0,40}\)\s*\{[^{}]{0,120}return\s+[A-Za-z_$][\w$]*\[\d+\]",
                      src)
    print(f"    命中 {len(hits)}")
    for h in hits[:2]:
        print(f"    {h[:110]!r}")
