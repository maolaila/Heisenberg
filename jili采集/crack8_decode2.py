"""Jscrambler 解混淆 第二步：还原所有拼接字符串。

真实形态（从样本确认）：
    A09=[arguments];
    A09[7]="F"; A09[3]="U"; ...          ← 字符串池，逐项赋值
    case 207:A09[625]=A09[73];A09[625]+=A09[83];...  ← 拼接链

本脚本：
1. 收集 A09[N]="..." 的池
2. 收集 A09[N]=A09[a] / A09[N]+=A09[b] 的链
3. 还原出字符串
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
t = Path("crack/deobf_escapes.js").read_text(encoding="utf-8", errors="replace")
OUT = Path("crack")

# 1. 池变量名：直接从样本确认是 A09（形如 A09=[arguments];A09[7]="F";...）
pool_name = "A09"
if f"{pool_name}=[arguments]" not in t and f"{pool_name} = [arguments]" not in t:
    m = re.search(r"\b([A-Za-z_$][\w$]*)\[(\d+)\]=\"[A-Za-z]{1,4}\";\1\[\d+\]=", t)
    if m:
        pool_name = m.group(1)
print(f"池变量: {pool_name}")

# 2. 收集字符串池：NAME[N]="..."
assign_re = re.compile(
    rf"\b{re.escape(pool_name)}\[(\d+)\]\s*=\s*'((?:[^'\\]|\\.)*)'"
)
assign_re2 = re.compile(
    rf'\b{re.escape(pool_name)}\[(\d+)\]\s*=\s*"((?:[^"\\]|\\.)*)"'
)
pool: dict[int, str] = {}
for mm in assign_re.finditer(t):
    pool[int(mm.group(1))] = mm.group(2)
for mm in assign_re2.finditer(t):
    pool.setdefault(int(mm.group(1)), mm.group(2))
print(f"池项: {len(pool)}")

# 3. 收集拼接链
pat = re.compile(
    rf"\b{re.escape(pool_name)}\[(\d+)\]\s*(=|\+=)\s*{re.escape(pool_name)}\[(\d+)\]"
)
chains: dict[int, list[int]] = {}
cur = None
srcs: list[int] = []
for mm in pat.finditer(t):
    dest, op, src = int(mm.group(1)), mm.group(2), int(mm.group(3))
    if op == "=":
        if cur is not None and srcs:
            chains.setdefault(cur, srcs)
        cur, srcs = dest, [src]
    else:
        if cur == dest:
            srcs.append(src)
        else:
            if cur is not None and srcs:
                chains.setdefault(cur, srcs)
            cur, srcs = dest, [src]
if cur is not None and srcs:
    chains.setdefault(cur, srcs)

print(f"拼接链: {len(chains)}")

decoded: dict[int, str] = {}
miss = 0
for dest, srcs in chains.items():
    parts = []
    ok = True
    for s in srcs:
        if s in pool:
            parts.append(pool[s])
        else:
            ok = False
            break
    if ok:
        decoded[dest] = "".join(parts)
    else:
        miss += 1

print(f"还原成功: {len(decoded)}  缺池项: {miss}")

# 4. 排序输出
print("\n=== 还原出的字符串（按 dest 排序，前 60）")
for k in sorted(decoded)[:60]:
    v = decoded[k]
    if v and len(v) < 80:
        print(f"  [{k:4}] {v!r}")

Path(OUT / "strings.json").write_text(
    json.dumps({str(k): v for k, v in sorted(decoded.items())}, ensure_ascii=False, indent=1),
    encoding="utf-8",
)

# 5. 关键词
KW = ["license", "version", "check", "host", "domain", "token", "sign", "valid",
      "expire", "guard", "opus", "audio", "report", "emit", "SuperRich", "jscram",
      "debug", "webdriver", "url", "api"]
print("\n=== 关键词命中")
found = {}
for kw in KW:
    hits = [(k, v) for k, v in decoded.items() if kw.lower() in v.lower()]
    if hits:
        found[kw] = hits
        print(f"  {kw}: {len(hits)}")
        for k, v in hits[:4]:
            print(f"     [{k}] {v!r}")
print(f"\n-> crack/strings.json  ({len(decoded)} 条)")
