"""诊断 aeon-script/index.1be1b.js（6MB, pool=t7Wq）为什么折叠/替换都是 0。

现象：
  [inline] pool=t7Wq 431项 折叠0 替换0 池引用 13794->13794
  [deflatten] 349块 状态机 375->22 (94.1%)
  [selfcheck] FAIL: syntax FAIL; pool_ref_reduction=0.011<0.8

推测：这个包的池不是 `X[k]+=X[j]` 形态，而是别的（比如 X[k]=X[a]+X[b] 或直接调用）。
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

P = Path(r"D:\gamehub-calc\vendor-capture\jili\objects") / "??"
# 从上次日志找：aeon-script/index.1be1b.js
import json
INV = Path(r"D:\work-jobs\bxs\code\破解流水线\re_out\generality_v4.json")
if INV.exists():
    rows = json.loads(INV.read_text(encoding="utf-8"))["rows"]
    hit = [r for r in rows if r.get("shape", "").startswith("S2")]
    if hit:
        P = Path(hit[0]["js"])
        print(f"用 {hit[0]['gid']} 的 js: {P}")
        print(f"  url: {hit[0]['url']}")
        print(f"  size: {P.stat().st_size:,}")

src = P.read_text(encoding="utf-8", errors="replace")
print(f"\n文件 {len(src):,} chars")

POOL = "t7Wq"
print(f"\n=== {POOL} 的形态")
pats = {
    "POOL[n] = 'str'": rf"\b{POOL}\[\d+\]\s*=\s*[\"']",
    "POOL[n] += POOL[m]": rf"\b{POOL}\[\d+\]\s*\+=\s*{POOL}\[\d+\]",
    "POOL[n] = POOL[m]": rf"\b{POOL}\[\d+\]\s*=\s*{POOL}\[\d+\]",
    "POOL[n] = POOL[a]+POOL[b]": rf"\b{POOL}\[\d+\]\s*=\s*{POOL}\[\d+\]\s*\+\s*{POOL}\[\d+\]",
    "POOL[n] = X(Y)": rf"\b{POOL}\[\d+\]\s*=\s*\w+\([^)]*\)",
    "POOL[n] 出现总次数": rf"\b{POOL}\[",
}
for k, pat in pats.items():
    print(f"  {k:32} {len(re.findall(pat, src))}")

print(f"\n=== 池声明附近（找 {POOL} = ...）")
for m in re.finditer(rf"\b{POOL}\s*=\s*([^;]{{0,60}})", src):
    print(f"  @{m.start()}: {POOL} = {m.group(1)[:60]!r}")
    if m.start() > 0:
        print(f"     ctx: {src[max(0,m.start()-160):m.start()+200]!r}")
    break

print(f"\n=== 池元素的赋值样例（前 8 个不同的）")
seen = set()
for m in re.finditer(rf"\b{POOL}\[(\d+)\]\s*(\+?=)\s*([^;]{{0,50}});", src):
    key = (m.group(2), m.group(3)[:20])
    if key in seen:
        continue
    seen.add(key)
    print(f"  [{m.group(1)}] {m.group(2)} {m.group(3)[:50]!r}")
    if len(seen) >= 8:
        break

print(f"\n=== 是否有 arguments 池声明")
for m in re.finditer(r"=\s*\[arguments\]", src):
    s = max(0, m.start() - 120)
    print(f"  @{m.start()}: ...{src[s:m.start()+60]!r}")
    break

print(f"\n=== 索引名统计（最常被 X[n] 的）")
c = Counter(m.group(1) for m in re.finditer(r"\b([A-Za-z_$][\w$]{0,12})\[(\d{1,4})\]", src))
for n, k in c.most_common(8):
    print(f"  {n:14} {k}")

print(f"\n=== 语法检查")
import subprocess, tempfile
tmp = Path(tempfile.gettempdir()) / "_diag.js"
tmp.write_text(src, encoding="utf-8")
r = subprocess.run(["node", "--check", str(tmp)], capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
print(f"  原始 node --check: {'PASS' if r.returncode==0 else 'FAIL'}")
if r.returncode:
    print(" ", (r.stderr or "")[:200])
