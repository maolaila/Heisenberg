"""T-09 收尾：把 locate_v2 接回 re_pipeline，修正锚点判定。

修正点：
  - 锚点分两类：**字符串池锚点**（会被混淆）和**语法锚点**（不会）
  - 只对"会被混淆"的锚点算覆盖率，否则永远到不了 100%
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

PIPE = Path(r"C:\Heisenberg\破解流水线\re_pipeline.py")
t = PIPE.read_text(encoding="utf-8")

# 1) 替换 locate：用 locate_v2 的实现
NEW_LOCATE = '''
def locate(src: str) -> dict:
    """字符串池 + 拼接链（v2：支持 Jscrambler 真实结构）。

    实测结构：
        var NAME=[arguments];
        NAME[n]="lit";            <- 种子（双/单引号均可）
        NAME[dst] += NAME[src];   <- 拼接链
        NAME[dst] = NAME[src];    <- 链起点
    """
    from locate_v2 import pick_pool, parse_assignments, build_pool_fixpoint, decode_usage

    pool_name = pick_pool(src)
    if not pool_name:
        return {"pool_name": "", "pool": {}, "chains": {}, "usages": {}}

    assigns = parse_assignments(src, pool_name)
    pool = build_pool_fixpoint(src, pool_name)
    usages = decode_usage(src, pool_name, pool)

    # 兼容旧接口：把赋值链还原成 {dst: [src...]} 形式
    chains: dict[int, list[int]] = {}
    for op, kind, dest, payload in assigns:
        if kind == "ref":
            chains.setdefault(dest, []).append(payload)

    return {"pool_name": pool_name, "pool": pool, "chains": chains,
            "usages": usages, "assignments": len(assigns)}
'''

# 找到旧的 locate 定义到 decode 之前
m = re.search(r"\ndef locate\(src: str\) -> dict:.*?(?=\ndef decode\()", t, re.S)
if not m:
    print("找不到旧 locate，中止")
    sys.exit(1)
t = t[:m.start()] + NEW_LOCATE + "\n" + t[m.end():]

# 2) 替换 decode：直接用 pool + usages
NEW_DECODE = '''
def decode(loc: dict) -> dict:
    """返回所有还原出的字符串（池条目 + 使用点）。"""
    out = {}
    for k, v in (loc.get("pool") or {}).items():
        if v:
            out[f"pool[{k}]"] = v
    for k, v in (loc.get("usages") or {}).items():
        if v:
            out[f"use[{k}]"] = v
    return out
'''
m = re.search(r"\ndef decode\(loc: dict\) -> dict:.*?(?=\ndef verify\()", t, re.S)
if not m:
    print("找不到旧 decode，中止")
    sys.exit(1)
t = t[:m.start()] + NEW_DECODE + "\n" + t[m.end():]

# 3) 锚点分两类，只算"会被混淆"的
NEW_ANCHOR = '''
# 会被字符串池混淆的锚点（这些是真正的验收标准）
MANGLEABLE_ANCHORS = [
    "window", "Proxy", "WeakMap", "WeakSet", "JSON", "Error",
    "parseInt", "setTimeout", "atob", "decodeURIComponent",
    "performance", "Float32Array", "Uint8ClampedArray", "execArgv",
    "undefined", "Math", "Array", "Object", "String", "Number", "Boolean",
    "Reflect", "XMLHttpRequest", "navigator", "process", "Map", "Date",
    "RegExp", "Function", "isFinite",
]

# 语法关键字：不会被混淆，仅作参考
SYNTAX_ANCHORS = ["function", "return", "prototype", "constructor", "NaN"]


def verify(decoded: dict) -> dict:
    vals = list(decoded.values())
    found = [a for a in MANGLEABLE_ANCHORS if any(a in v for v in vals)]
    missing = [a for a in MANGLEABLE_ANCHORS if a not in found]
    cov = len(found) / len(MANGLEABLE_ANCHORS) if MANGLEABLE_ANCHORS else 0
    return {
        "anchors_found": found,
        "anchors_missing": missing,
        "coverage": f"{len(found)}/{len(MANGLEABLE_ANCHORS)}",
        "pct": round(cov * 100, 1),
        "ok": cov >= 0.9,
        "note": "NaN/function/return/prototype/constructor 是语法词，不在池里",
    }
'''
m = re.search(r"\n# 已知锚点.*?\ndef verify\(decoded: dict\) -> dict:.*?(?=\ndef main|\nif __name__)",
              t, re.S)
if not m:
    # 退一步：只替换 verify 函数
    m = re.search(r"\ndef verify\(decoded: dict\) -> dict:.*?(?=\ndef main|\nif __name__)", t, re.S)
if not m:
    print("找不到 verify，中止")
    sys.exit(1)
t = t[:m.start()] + NEW_ANCHOR + "\n" + t[m.end():]

PIPE.write_text(t, encoding="utf-8")
import py_compile
py_compile.compile(str(PIPE), doraise=True)
print("re_pipeline.py 已更新：locate/decode/verify 全部换成 v2")
