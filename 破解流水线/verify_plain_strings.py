"""验证：4 个 argpool=0 的包，是不是"只做了控制流平坦化，字符串没藏"。

判据：
  - 若字符串明文可见（能直接 grep 到 API 名）-> 字符串未混淆
  - 但 case/switch 很多 -> 控制流平坦化确实做了
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(r"C:\Heisenberg\jili采集")

FILES = ["_virtual_cc-DEJgMPiz.js", "cc.34338.js", "index.js"]

# 若字符串没藏，这些 API 名应该直接出现在源码里
PROBE = ["getElementById", "addEventListener", "querySelector",
         "requestAnimationFrame", "localStorage", "XMLHttpRequest",
         "JSON.stringify", "Math.floor", "Array.isArray",
         "Object.keys", "String.fromCharCode", "prototype",
         "console.log", "createElement"]

for name in FILES:
    p = next(ROOT.rglob(name), None)
    if not p:
        continue
    src = p.read_text(encoding="utf-8", errors="replace")
    print(f"\n{'=' * 76}\n=== {name}  {len(src):,}")

    hit = [(a, src.count(a)) for a in PROBE if a in src]
    print(f"\n[1] 明文 API 名命中 {len(hit)}/{len(PROBE)}")
    for a, n in hit[:10]:
        print(f"    {a:26} {n}")

    print("\n[2] 控制流平坦化形态")
    forms = {
        "for(;X!==N;)switch(X)": r"for\s*\(\s*;\s*([A-Za-z_$][\w$]*(?:\[\d+\])?)\s*!==\s*\d+\s*;\s*\)\s*\{\s*switch",
        "while(X!==N)switch(X)": r"while\s*\(\s*([A-Za-z_$][\w$]*(?:\[\d+\])?)\s*!==\s*\d+\s*\)\s*\{?\s*switch",
        "switch(X){case N:": r"switch\s*\(\s*([A-Za-z_$][\w$]*(?:\[\d+\])?)\s*\)\s*\{",
        "for(;;)switch(X)": r"for\s*\(\s*;\s*;\s*\)\s*\{?\s*switch",
    }
    for k, pat in forms.items():
        print(f"    {k:26} {len(re.findall(pat, src))}")

    print("\n[3] 转义密度")
    u = len(re.findall(r"\\u[0-9a-fA-F]{4}", src))
    x = len(re.findall(r"\\x[0-9a-fA-F]{2}", src))
    print(f"    \\uXXXX={u}  \\xXX={x}")

    print("\n[4] 是否有字符串池特征")
    print(f"    =[arguments]        {len(re.findall(r'=\s*\[arguments\]', src))}")
    print(f"    X[n]+=X[m]          {len(re.findall(r'([A-Za-z_$][\w$]{0,14})\[(\d+)\]\s*\+=\s*\1\[(\d+)\]', src))}")
    print(f"    X[n]=X[m]           {len(re.findall(r'([A-Za-z_$][\w$]{0,14})\[(\d+)\]\s*=\s*\1\[(\d+)\]', src))}")
    print(f"    X[n]='str'          {len(re.findall(r'[A-Za-z_$][\w$]{0,14}\[(\d+)\]\s*=\s*[\"\']', src))}")

    # 5. 结论
    plain = len(hit) >= 5
    flat = len(re.findall(r"for\s*\(\s*;\s*[A-Za-z_$][\w$]*(?:\[\d+\])?\s*!==\s*\d+\s*;\s*\)", src)) > 20
    print(f"\n[5] 判定: 字符串明文={plain}  控制流平坦化={flat}")
    if plain and flat:
        print("    => 只做了控制流平坦化，字符串未混淆（无需 locate）")
