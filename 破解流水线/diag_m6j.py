"""查 m6J / t7Wq 为什么解析不出池。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
OUT = Path(r"D:\work-jobs\bxs\gamehub-deliver\0495_Boxing_King_Title_Match")

CASES = [
    ("bkex/assets/main/index.83574.js", "m6J"),
    ("aeon/3.8/web-mobile/assets/aeon-script/index.1be1b.js", "t7Wq"),
]

for rel, pool in CASES:
    p = OUT / "files" / rel
    if not p.exists():
        print(f"缺 {rel}")
        continue
    src = p.read_text(encoding="utf-8", errors="replace")
    print(f"\n{'='*72}\n{Path(rel).name}  pool={pool}  {len(src):,}")

    # 声明
    for m in re.finditer(rf"\b{re.escape(pool)}\s*=\s*([^;]{{0,50}})", src):
        print(f"  声明 @{m.start()}: {pool} = {m.group(1)[:50]!r}")
        break

    # 该池的所有赋值形态
    pats = {
        "P[n] += 'str'": rf"\b{pool}\[\d+\]\s*\+=\s*[\"']",
        "P[n] = 'str'": rf"\b{pool}\[\d+\]\s*=\s*[\"']",
        "P[n] += P[m]": rf"\b{pool}\[\d+\]\s*\+=\s*{pool}\[\d+\]",
        "P[n] = P[m]": rf"\b{pool}\[\d+\]\s*=\s*{pool}\[\d+\]",
        "P[n] = X(Y)": rf"\b{pool}\[\d+\]\s*=\s*[A-Za-z_$][\w$]*\s*\(",
        "P[n] 任意赋值": rf"\b{pool}\[\d+\]\s*[+\-]?=",
        "P[n] 读取": rf"\b{pool}\[\d+\]",
    }
    for k, pat in pats.items():
        print(f"    {k:18} {len(re.findall(pat, src))}")

    # 样例：看实际的赋值
    print(f"  === 前 5 个赋值样例")
    cnt = 0
    for m in re.finditer(rf"\b{pool}\[\d+\]\s*[+\-]?=\s*[^;,)]{{0,40}}", src):
        print(f"    {m.group(0)[:70]!r}")
        cnt += 1
        if cnt >= 5:
            break

    # 是否在函数内用 arguments 传入
    n_decl = len(re.findall(rf"{re.escape(pool)}\s*=\s*\[arguments\]", src))
    print(f"  === 是否有 {pool} = [arguments]: {n_decl}")
