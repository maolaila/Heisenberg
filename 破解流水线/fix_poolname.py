"""修 inline_safe2：池名不能硬编码 A09。

实测 bug：
  aeon 包池名是 t7Wq，但 inline_positional 默认 pool="A09"
  -> 折叠 0、替换 0、池引用 13794->13794

修法：从 loc["pool_name"] 读，并显式传入。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
P = Path(__file__).resolve().parent / "inline_safe2.py"
t = P.read_text(encoding="utf-8")

# 1) inline_positional 增加 pool 参数透传（已有 pool 参数，确认签名）
if "def inline_positional(src: str, pool_map: dict[int, str],\n                      pool: str = \"A09\")" not in t:
    t = t.replace(
        'def inline_positional(src: str, pool_map: dict[int, str],\n'
        '                      pool: str = "A09") -> tuple[str, dict]:',
        'def inline_positional(src: str, pool_map: dict[int, str],\n'
        '                      pool: str = "A09") -> tuple[str, dict]:')

# 2) main() 里改成从 loc 读池名
t = t.replace(
    '    out, st = inline_positional(src, pool_map)',
    '    out, st = inline_positional(src, pool_map,\n'
    '                                pool=loc.get("pool_name") or "A09")')

P.write_text(t, encoding="utf-8")
import py_compile
py_compile.compile(str(P), doraise=True)
print("inline_safe2.py 已修")

# 3) autocrack 里也要传池名
A = Path(__file__).resolve().parent / "autocrack.py"
a = A.read_text(encoding="utf-8")
a = a.replace(
    '    out, st = inline_positional(src, pool_map)',
    '    out, st = inline_positional(src, pool_map,\n'
    '                                pool=loc.get("pool_name") or "A09")')
A.write_text(a, encoding="utf-8")
py_compile.compile(str(A), doraise=True)
print("autocrack.py 已修")

# 4) 检查 re_pipeline.locate 是否真能拿到正确池名
sys.path.insert(0, str(Path(__file__).resolve().parent))
from re_pipeline import locate
import json
INV = Path(r"D:\work-jobs\bxs\code\破解流水线\re_out\generality_v4.json")
rows = json.loads(INV.read_text(encoding="utf-8"))["rows"]
hit = [r for r in rows if r.get("shape", "").startswith("S2")]
if hit:
    p = Path(hit[0]["js"])
    src = p.read_text(encoding="utf-8", errors="replace")
    loc = locate(src)
    print(f"\n重测 locate: pool_name={loc.get('pool_name')!r} "
          f"pool={len(loc.get('pool') or {})} 项")
    # 用正确池名内联
    from inline_safe2 import inline_positional
    pool_map = {}
    for k, v in (loc.get("pool") or {}).items():
        try:
            idx = int(k)
        except (TypeError, ValueError):
            continue
        if isinstance(v, str) and v and not v.isdigit():
            pool_map[idx] = v
    out, st = inline_positional(src, pool_map,
                                pool=loc.get("pool_name") or "A09")
    print(f"内联: 折叠{st['folded']} 替换{st['replaced']} "
          f"左侧保留{st['left_intact']}")
    n0 = len(re.findall(rf"\b{re.escape(loc.get('pool_name',''))}\[\d+\]", src))
    n1 = len(re.findall(rf"\b{re.escape(loc.get('pool_name',''))}\[\d+\]", out))
    print(f"池引用 {n0} -> {n1}  (降 {1-n1/max(1,n0):.1%})")
