"""T-11 第二步：确认 toString / getOwnPropertyDescriptor 是否构成自校验。

如果只是普通的 toString 调用（比如把对象转字符串），就不是反调试。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
src = Path(r"C:\Heisenberg\破解流水线\re_out\index.2676d.deflat.js").read_text(
    encoding="utf-8", errors="replace")

print("=== toString 的所有出现")
for i, m in enumerate(re.finditer(r"toString", src)):
    s = max(0, m.start() - 240)
    print(f"\n[{i}] @{m.start()}")
    print("  ", repr(src[s:m.end() + 200]))

print("\n" + "=" * 70)
print("=== getOwnPropertyDescriptor 上下文")
for m in re.finditer(r"getOwnPropertyDescriptor", src):
    s = max(0, m.start() - 260)
    print("  ", repr(src[s:m.end() + 260]))

print("\n" + "=" * 70)
print("=== setTimeout 上下文（看是否用于反调试轮询）")
for i, m in enumerate(re.finditer(r"setTimeout", src)):
    s = max(0, m.start() - 160)
    print(f"\n[{i}] @{m.start()}")
    print("  ", repr(src[s:m.end() + 220]))

print("\n" + "=" * 70)
print("=== 是否有 Function 构造器（eval 类）")
for kw in ("new Function", "eval(", "Function("):
    print(f"  {kw!r}: {src.count(kw)}")

print("\n=== 结论判定")
has_debugger = bool(re.search(r"\bdebugger\b", src))
has_perf = "performance.now" in src
has_proxy = bool(re.search(r"\bnew\s+Proxy\b", src))
has_console = bool(re.search(r"\bconsole\.", src))
has_eval = src.count("eval(") > 0
print(f"  debugger 语句:  {has_debugger}")
print(f"  performance.now: {has_perf}")
print(f"  new Proxy:       {has_proxy}")
print(f"  console.*:       {has_console}")
print(f"  eval(:           {has_eval}")
verdict = not any([has_debugger, has_perf, has_proxy, has_console, has_eval])
print(f"\n  => 无运行时反调试: {verdict}")
