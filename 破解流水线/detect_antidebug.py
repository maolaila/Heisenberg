"""T-11 第一步：探测样本里的反调试 / 自校验 / 环境检测机制。

Jscrambler 常见手法（按出现频率）：
  1. debugger 语句（定时器里反复触发）
  2. performance.now() 时间差检测（断点会让时间突变）
  3. Proxy / toString 篡改检测（检测自己被 hook）
  4. console 检测（console.log 的 getter）
  5. 函数体文本自校验（Function.prototype.toString 比对）
  6. 堆栈深度检测（Error().stack）
  7. Date 检测（时间跳变）
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

TARGETS = [
    Path(r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js"),
    Path(r"C:\Heisenberg\破解流水线\re_out\index.2676d.deflat.js"),
]

# 特征表：(名字, 正则/子串, 是否正则)
SIGNS = [
    ("debugger 语句", r"\bdebugger\b", True),
    ("performance.now", "performance", False),
    ("Date.now", "Date.now", False),
    ("new Date()", "new Date", False),
    ("console 访问", "console", False),
    ("Function.toString", "toString", False),
    ("Error().stack", ".stack", False),
    ("Proxy 构造", "Proxy", False),
    ("defineProperty (getter)", "defineProperty", False),
    ("setInterval", "setInterval", False),
    ("setTimeout", "setTimeout", False),
    ("requestAnimationFrame", "requestAnimationFrame", False),
    ("MutationObserver", "MutationObserver", False),
    ("Object.freeze", "freeze", False),
    ("seal", "seal", False),
    ("getOwnPropertyDescriptor", "getOwnPropertyDescriptor", False),
    ("HasInstance", "hasInstance", False),
    ("Reflect.apply", "Reflect", False),
    ("WebAssembly", "WebAssembly", False),
    ("Worker", "Worker", False),
    ("navigator.webdriver", "webdriver", False),
    ("sourceMappingURL", "sourceMappingURL", False),
]

for f in TARGETS:
    if not f.exists():
        continue
    src = f.read_text(encoding="utf-8", errors="replace")
    print(f"\n=== {f.name}  ({len(src):,} chars)")
    for name, pat, is_re in SIGNS:
        if is_re:
            n = len(re.findall(pat, src))
        else:
            n = src.count(pat)
        if n:
            print(f"   {name:26} {n:5}")

# 细看 debugger 的上下文
src = TARGETS[1].read_text(encoding="utf-8", errors="replace")
print("\n=== debugger 出现的位置与上下文")
for i, m in enumerate(re.finditer(r"\bdebugger\b", src)):
    if i >= 5:
        break
    s = max(0, m.start() - 160)
    print(f"\n  [{i}] @{m.start()}")
    print("   ", repr(src[s:m.end() + 160]))

print("\n=== 自校验特征：toString 比对")
for i, m in enumerate(re.finditer(r"toString\(\)", src)):
    if i >= 4:
        break
    s = max(0, m.start() - 200)
    print(f"\n  [{i}] @{m.start()}")
    print("   ", repr(src[s:m.end() + 120]))

print("\n=== 定时器 + debugger 组合")
for m in re.finditer(r"(setInterval|setTimeout)\s*\([^)]{0,200}debugger", src, re.S):
    s = max(0, m.start() - 80)
    print("  ", repr(src[s:m.end() + 200]))
