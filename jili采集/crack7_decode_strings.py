"""还原 Jscrambler 的"下标化字符串"。

样本形态：
    A09[625]=A09[73]; A09[625]+=A09[83]; A09[625]+=A09[45]; ...
含义：把 A09 里若干下标的字符拼起来，得到一个字符串。

做法：
1. 找到字符串池数组（形如 ["x","y",...] 或 关于 A09 的初始化）
2. 找所有 `X[N]=X[a]; X[N]+=X[b]; ...` 或 `X[N]+=X[b]` 的链
3. 按顺序拼出实际字符串，输出映射表
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
t = Path("crack/deobf_escapes.js").read_text(encoding="utf-8", errors="replace")
OUT = Path("crack")
print(f"len {len(t):,}")

# 1. 找字符串池：形如 var A09=["a","b",...] 或 A09=[...]
pool = None
pool_name = None
m = re.search(r"([A-Za-z_$][\w$]*)\s*=\s*\[((?:\s*'(?:[^'\\]|\\.)*'\s*,){50,}\s*'(?:[^'\\]|\\.)*'\s*)\]", t)
if m:
    pool_name = m.group(1)
    items = re.findall(r"'((?:[^'\\]|\\.)*)'", m.group(2))
    pool = items
    print(f"字符串池: {pool_name}  共 {len(pool)} 项")
    print("  前 20:", pool[:20])
else:
    # 也可能用双引号
    m = re.search(r'([A-Za-z_$][\w$]*)\s*=\s*\[((?:\s*"(?:[^"\\]|\\.)*"\s*,){50,}\s*"(?:[^"\\]|\\.)*"\s*)\]', t)
    if m:
        pool_name = m.group(1)
        items = re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(2))
        pool = items
        print(f"字符串池(双引号): {pool_name}  共 {len(pool)} 项")
        print("  前 20:", pool[:20])

if pool is None:
    print("没找到字符串池，尝试找 A09 的定义")
    for m in re.finditer(r"\b(A09)\b\s*=\s*\[", t):
        s = m.start()
        print("  ", t[s:s + 300].replace("\n", " ")[:300])
    sys.exit(0)

# 2. 找拼接链：X[N]=X[a]; 然后若干 X[N]+=X[b];
#    统一形式：NAME[dest] = NAME[src] (op='=') 后续 NAME[dest] += NAME[src]
assign_re = re.compile(
    r"([A-Za-z_$][\w$]*)\[(\d+)\]\s*=\s*[A-Za-z_$][\w$]*\[(\d+)\]"
)
append_re = re.compile(
    r"([A-Za-z_$][\w$]*)\[(\d+)\]\s*\+=\s*[A-Za-z_$][\w$]*\[(\d+)\]"
)

# 按出现顺序扫，遇到 dest 变化就封口
chains: dict[str, list[int]] = {}
cur_dest = None
cur_name = None
cur_srcs: list[int] = []

for m in re.finditer(
    r"([A-Za-z_$][\w$]*)\[(\d+)\]\s*(=|\+=)\s*[A-Za-z_$][\w$]*\[(\d+)\]", t
):
    name, dest, op, src = m.group(1), m.group(2), m.group(3), m.group(4)
    if name != pool_name:
        continue
    if op == "=":
        if cur_dest is not None and cur_srcs:
            chains.setdefault(cur_dest, cur_srcs)
        cur_dest, cur_name, cur_srcs = dest, name, [int(src)]
    else:
        if cur_dest == dest and cur_name == name:
            cur_srcs.append(int(src))
        else:
            if cur_dest is not None and cur_srcs:
                chains.setdefault(cur_dest, cur_srcs)
            cur_dest, cur_name, cur_srcs = dest, name, [int(src)]
if cur_dest is not None and cur_srcs:
    chains.setdefault(cur_dest, cur_srcs)

print(f"\n拼出 {len(chains)} 个字符串槽")

decoded: dict[str, str] = {}
for dest, srcs in chains.items():
    try:
        s = "".join(pool[i] for i in srcs)
    except IndexError:
        continue
    decoded[dest] = s

# 3. 输出可读的映射
sample = [(k, v) for k, v in decoded.items() if v]
print(f"可解析 {len(sample)} 个，样例（前 40）：")
for k, v in sample[:40]:
    print(f"  [{k}] = {v!r}")

(OUT / "strings.json").write_text(
    json.dumps(decoded, ensure_ascii=False, indent=1), encoding="utf-8"
)
print(f"\n-> crack/strings.json")

# 4. 在解密后的字符串里找关键词
KW = ["license", "version", "check", "host", "domain", "token", "sign",
      "valid", "expire", "guard", "opus", "audio", "report", "emit", "SuperRich"]
print("\n=== 解密出的字符串里的关键词")
for kw in KW:
    hits = [(k, v) for k, v in decoded.items() if kw.lower() in v.lower()]
    if hits:
        print(f"  {kw}:")
        for k, v in hits[:5]:
            print(f"     [{k}] {v!r}")
