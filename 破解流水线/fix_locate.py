"""修 locate：正确识别池变量（选"最多 [N]='...' 赋值"的那个）。"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")


def unescape(src: str) -> str:
    def u(m):
        try:
            return chr(int(m.group(1), 16))
        except ValueError:
            return m.group(0)

    def x(m):
        try:
            return chr(int(m.group(1), 16))
        except ValueError:
            return m.group(0)

    return re.sub(r"\\x([0-9a-fA-F]{2})", x, re.sub(r"\\u([0-9a-fA-F]{4})", u, src))


def find_pool_name(src: str) -> str | None:
    """池变量 = 拥有最多 NAME[N]='...' 赋值的那个。"""
    counts: dict[str, int] = {}
    for m in re.finditer(r"\b([A-Za-z_$][\w$]*)\[(\d+)\]\s*=\s*'((?:[^'\\]|\\.)*)'", src):
        counts[m.group(1)] = counts.get(m.group(1), 0) + 1
    if not counts:
        return None
    return max(counts, key=counts.get)


def locate(src: str):
    name = find_pool_name(src)
    if not name:
        return {"pool_name": None, "pool": {}, "chains": {}}
    pool = {}
    for mm in re.finditer(rf"\b{re.escape(name)}\[(\d+)\]\s*=\s*'((?:[^'\\]|\\.)*)'", src):
        pool[int(mm.group(1))] = mm.group(2)
    pat = re.compile(rf"\b{re.escape(name)}\[(\d+)\]\s*(=|\+=)\s*{re.escape(name)}\[(\d+)\]")
    chains, cur, srcs = {}, None, []
    for mm in pat.finditer(src):
        dest, op, s = int(mm.group(1)), mm.group(2), int(mm.group(3))
        if op == "=":
            if cur is not None and srcs:
                chains.setdefault(cur, srcs)
            cur, srcs = dest, [s]
        elif cur == dest:
            srcs.append(s)
        else:
            if cur is not None and srcs:
                chains.setdefault(cur, srcs)
            cur, srcs = dest, [s]
    if cur is not None and srcs:
        chains.setdefault(cur, srcs)
    return {"pool_name": name, "pool": pool, "chains": chains}


p = Path(sys.argv[1])
src = unescape(p.read_text(encoding="utf-8", errors="replace"))
loc = locate(src)
print(f"pool={loc['pool_name']} items={len(loc['pool'])} chains={len(loc['chains'])}")
dec = {}
for dest, srcs in loc["chains"].items():
    parts = [loc["pool"][s] for s in srcs if s in loc["pool"]]
    if len(parts) == len(srcs) and parts:
        dec[dest] = "".join(parts)
print(f"decoded {len(dec)}")
for k in sorted(dec)[:15]:
    print(f"  [{k}] {dec[k]!r}")
