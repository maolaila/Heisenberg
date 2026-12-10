"""把 deflatten_v3 接进 crack.py，替换旧的 stage_deflatten。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
P = Path(r"C:\Heisenberg\破解流水线\crack.py")
t = P.read_text(encoding="utf-8")

OLD = '''def stage_deflatten(src: str) -> tuple[str, int]:
    from deflatten import flatten_all

    out, blocks = flatten_all(src)
    return out, len(blocks)'''

NEW = '''def stage_deflatten(src: str) -> tuple[str, dict]:
    """控制流展平（v3：支持 var S / S[n] 两种状态变量）。"""
    from deflatten_v3 import flatten_all

    out, blocks = flatten_all(src)
    full = sum(1 for b in blocks if b["visited"] == b["cases"])
    return out, {
        "blocks": len(blocks),
        "full_cover": full,
        "visited_ge2": sum(1 for b in blocks if b["visited"] >= 2),
    }'''

if "deflatten_v3" not in t:
    t = t.replace(OLD, NEW, 1)
    # 调用处要改
    t = t.replace('s3, nblk = stage_deflatten(s2)',
                  's3, dstat = stage_deflatten(s2)')
    t = t.replace('print(f"[7] deflat   {nblk} 个状态机 -> 顺序块")',
                  'print(f"[7] deflat   {dstat[\'blocks\']} 个状态机 -> 顺序块 "\n'
                  '          f"(全解 {dstat[\'full_cover\']})")')
    t = t.replace('"deflatten_blocks": nblk,', '"deflatten": dstat,')
    P.write_text(t, encoding="utf-8")
    print("crack.py 已接入 deflatten_v3")

import py_compile
py_compile.compile(str(P), doraise=True)
print("ok")
