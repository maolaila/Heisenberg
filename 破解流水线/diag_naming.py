"""定位 naming 阶段为什么让语法崩。

关键：s3 是 PASS 的，但 autocrack 最终报 syntax FAIL，
说明问题在 apply_rename。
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
import semantic_rename2 as sr2

INV = HERE / "re_out" / "generality_v4.json"
rows = json.loads(INV.read_text(encoding="utf-8"))["rows"]
big = [r for r in rows if r.get("size", 0) > 5_000_000 and
       r.get("shape", "").startswith("S2")]
P = Path(big[0]["js"])
src = P.read_text(encoding="utf-8", errors="replace")
print(f"样本 {P.name}  {len(src):,}")

# 复现 autocrack 的 s3
from unescape_min import unescape_strings_only
from re_pipeline import locate
from inline_safe2 import inline_positional
from deflatten_v3 import flatten_all

s1, _ = unescape_strings_only(src)
loc = locate(s1)
pm = {}
for k, v in (loc.get("pool") or {}).items():
    try:
        i = int(k)
    except (TypeError, ValueError):
        continue
    if isinstance(v, str) and v and not v.isdigit():
        pm[i] = v
s2, _ = inline_positional(s1, pm, pool=loc.get("pool_name") or "A09")
s3, blocks = flatten_all(s2)


def chk(s: str) -> tuple[bool, str]:
    f = Path(tempfile.gettempdir()) / "_nk.js"
    f.write_text(s, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(f)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.returncode == 0, (r.stderr or "")


ok, _ = chk(s3)
print(f"s3 syntax: {'PASS' if ok else 'FAIL'}")

# 找切片
clean = sr2.make_clean(s3)
slices = sr2.find_slices(s3, clean)
print(f"切片 {len(slices)}  变量 {sum(len(s.names) for s in slices)}")

# 逐片应用命名，看第几个崩
RULES = [
    (r"\bfor\s*\(\s*(?:var\s+)?{n}\s*=\s*0\s*;", "idx"),
    (r"=\s*{n}\.length\s*;", "len"),
    (r"\b{n}\.prototype\b", "Cls"),
    (r"new\s+{n}\s*\(", "Cls"),
    (r"\b{n}\.(?:call|apply|bind)\s*\(", "fn"),
    (r"\b{n}\.push\s*\(", "list"),
    (r"\b{n}\.join\s*\(", "list"),
    (r"\b{n}\s*\+=\s*[\"']", "str"),
    (r"\b{n}\.length\b", "arr"),
    (r"\b{n}\[", "arr"),
    (r"\b{n}\s*\(", "fn"),
    (r"\b{n}\s*\+=", "acc"),
    (r"\b{n}\.[A-Za-z_$][\w$]*\s*[=(]", "obj"),
    (r"typeof\s+{n}\b", "val"),
    (r"\b{n}\s*=\s*[\"']", "str"),
    (r"\b{n}\s*=\s*new\s+", "inst"),
    (r"\+\+\s*{n}\b|\b{n}\+\+", "num"),
    (r"if\s*\(\s*{n}\b", "cond"),
]


def rules_name(text, names):
    out = {}
    for nm in names:
        e = re.escape(nm)
        for pat, label in RULES:
            if re.search(pat.replace("{n}", e), text):
                out[nm] = label
                break
    return out


cur = s3
applied = 0
for sl in slices:
    got = rules_name(sl.text, sl.names)
    if not got:
        continue
    seg = cur[sl.start:sl.end + 1]
    for old, new in got.items():
        seg = re.sub(rf"(?<!\.)\b{re.escape(old)}\b", new, seg)
    nxt = cur[:sl.start] + seg + cur[sl.end + 1:]
    ok, err = chk(nxt)
    if not ok:
        print(f"\n!! 第 {applied+1} 个切片应用后崩")
        print(f"   scope [{sl.start}:{sl.end}]")
        print(f"   mapping: {got}")
        print(f"   err: {err[:300]}")
        print(f"\n   原始片段:")
        print(f"   {cur[sl.start:min(sl.end+2, sl.start+400)]!r}")
        break
    cur = nxt
    applied += 1
else:
    print(f"\n全部 {applied} 个切片应用后仍 PASS")
    print(f"最终 {len(cur):,} chars")
