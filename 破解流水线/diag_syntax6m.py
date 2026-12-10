"""诊断 6MB aeon 包：展平后语法为什么崩。

步骤：
  1. 逐步跑每个阶段，找哪一步语法开始失败
  2. 输出失败处附近代码
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(r"D:\work-jobs\bxs\code\破解流水线")
sys.path.insert(0, str(HERE))

# 找 6MB 样本
INV = HERE / "re_out" / "generality_v4.json"
rows = json.loads(INV.read_text(encoding="utf-8"))["rows"]
big = [r for r in rows if r.get("size", 0) > 5_000_000 and
       r.get("shape", "").startswith("S2")]
P = Path(big[0]["js"])
print(f"样本: {P.name}  {P.stat().st_size:,}  (gid={big[0]['gid']})")

src = P.read_text(encoding="utf-8", errors="replace")


def chk(s: str, label: str) -> tuple[bool, str]:
    f = Path(tempfile.gettempdir()) / f"_ck_{label}.js"
    f.write_text(s, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(f)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    ok = r.returncode == 0
    err = "" if ok else (r.stderr or "")
    print(f"  {label:16} {'PASS' if ok else 'FAIL'}  {len(s):,} chars")
    return ok, err


print("\n=== 逐阶段语法检查")
ok0, _ = chk(src, "raw")

from unescape_min import unescape_strings_only
s1, _ = unescape_strings_only(src)
ok1, e1 = chk(s1, "s1_unescape")

from re_pipeline import locate
loc = locate(s1)
from inline_safe2 import inline_positional
pool_map = {}
for k, v in (loc.get("pool") or {}).items():
    try:
        idx = int(k)
    except (TypeError, ValueError):
        continue
    if isinstance(v, str) and v and not v.isdigit():
        pool_map[idx] = v
s2, st = inline_positional(s1, pool_map, pool=loc.get("pool_name") or "A09")
ok2, e2 = chk(s2, "s2_inline")

from deflatten_v3 import flatten_all
s3, blocks = flatten_all(s2)
ok3, e3 = chk(s3, "s3_deflatten")

print(f"\n=== 失败定位")

if not ok2:
    print("  inline 阶段就崩了")
    # 提取错误行列
    m = re.search(r":(\d+)\n", e2)
    print("  err:", e2[:400])

if not ok3:
    print("  deflatten 阶段崩了（inline 是 OK 的）")
    print("  err head:", e3[:300])
    # 找 SyntaxError 的具体位置
    m = re.search(r"SyntaxError: ([^\n]+)", e3)
    if m:
        print("  SyntaxError:", m.group(1))
    # node 的报错是整行文件，用 offset 找
    # 尝试二分：找最小的崩掉的 deflatten 块
    print("\n  === 二分定位 ===")
    # 用 blocks 的顺序，逐步应用
    from deflatten_v3 import (SV, FLAT_RES, match_brace, split_cases,
                              find_transition, strip_state)

    cur = s2
    applied = 0
    for rnd in range(400):
        found = None
        for pat in FLAT_RES:
            ms = list(pat.finditer(cur))
            if ms:
                found = ms[-1]
                break
        if not found:
            break
        state = found.group(1)
        init, exitv = int(found.group(2)), int(found.group(3))
        ob = found.end() - 1
        cb = match_brace(cur, ob)
        if cb < 0:
            break
        body = cur[ob + 1:cb]
        cases = split_cases(body)
        c_, order, seen = init, [], set()
        while c_ is not None and c_ != exitv and c_ not in seen:
            seen.add(c_)
            code = cases.get(c_)
            if code is None:
                break
            order.append(c_)
            c_ = find_transition(code, state)
        if not order:
            break
        flat = "".join(cases[k] for k in order)
        flat = strip_state(flat, state)
        if not flat.strip():
            break
        j = cb + 1
        while j < len(cur) and cur[j] in " \t\r\n;":
            j += 1
        end = j + 1 if (j < len(cur) and cur[j] == "}") else cb + 1
        nxt = cur[:found.start()] + flat + cur[end:]
        okn, errn = chk(nxt, f"after_blk{applied+1}")
        if not okn:
            print(f"  !! 第 {applied+1} 个块导致语法崩:")
            print(f"     state={state} order_len={len(order)} "
                  f"flat_len={len(flat)}")
            print(f"     err: {(errn or '')[:200]}")
            print(f"     flat 片段: {flat[:300]!r}")
            break
        cur = nxt
        applied += 1
    print(f"  成功应用 {applied} 个块后崩")
