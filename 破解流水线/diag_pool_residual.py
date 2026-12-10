"""诊断：为什么池调用没清零（标准要求 0）。

现状：inline 后仍有 153-376 次 pool_calls。
可能原因：
  A. 池名识别错（还有别的池变量）
  B. 池元素的"链"没完全展开（引用未定义）
  C. 有些访问是 A09[n] 但 n 不在 pool_map 里
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(r"D:\work-jobs\bxs\code\破解流水线")
sys.path.insert(0, str(HERE))
from re_pipeline import locate

OUT = Path(r"D:\work-jobs\bxs\gamehub-deliver\0495_Boxing_King_Title_Match")
MAN = OUT / "manifest.json"
d = json.loads(MAN.read_text(encoding="utf-8"))

for f in d["files"]:
    if f.get("class") != "jscrambler" or f.get("action") != "replaced":
        continue
    p = OUT / "files" / f["path"]
    if not p.exists():
        continue
    src = p.read_text(encoding="utf-8", errors="replace")
    print(f"\n{'='*76}")
    print(f"{Path(f['path']).name}  {len(src):,} chars")
    print(f"  报告 pool_calls = {f['residual'].get('pool_calls')}")

    # 统计所有 X[n] 形态，找出最频繁的
    c = Counter()
    for m in re.finditer(r"\b([A-Za-z_$][\w$]{0,12})\[(\d{1,4})\]", src):
        c[m.group(1)] += 1
    print(f"  剩余 X[n] 形态（前 6）: {c.most_common(6)}")

    # 判断哪些可能是池
    for name, cnt in c.most_common(3):
        # 池特征：同名变量有大量数字索引
        if cnt < 20:
            continue
        # 看这个变量是否有 = [arguments] 或 大量赋值
        decl = len(re.findall(rf"\b{re.escape(name)}\s*=\s*\[arguments\]", src))
        seed = len(re.findall(rf"\b{re.escape(name)}\[\d+\]\s*=\s*[\"']", src))
        print(f"    {name:10} 索引{cnt:<5} [arguments]={decl} seed={seed}")

    # 抽样看真实的未清零访问
    print(f"\n  未清零访问样例（前 3）:")
    shown = 0
    for m in re.finditer(r"\b([A-Za-z_$][\w$]{0,12})\[(\d{1,4})\]", src):
        nm, idx = m.group(1), m.group(2)
        if c[nm] < 20:
            continue
        s = max(0, m.start() - 70)
        print(f"    {src[s:m.end()+50].replace(chr(10),' ')[-110:]}")
        shown += 1
        if shown >= 3:
            break
