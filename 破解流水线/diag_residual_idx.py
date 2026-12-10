"""查：残留的 m6J[n] 读取，索引是否在池里有定义。

如果是"索引不存在于池"，说明这些是**函数局部数组**，不是字符串池，
不该被替换（替换会破坏语义）。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(r"D:\work-jobs\bxs\code\破解流水线")
sys.path.insert(0, str(HERE))
from multi_pool2 import parse_all_pools

OUT = Path(r"D:\work-jobs\bxs\gamehub-deliver\0495_Boxing_King_Title_Match")
rel = "bkex/assets/main/index.83574.js"
src = (OUT / "files" / rel).read_text(encoding="utf-8", errors="replace")

pools = parse_all_pools(src)
print(f"文件 {len(src):,}")
for name, m in pools.items():
    print(f"  池 {name:8} {len(m):>4} 项  索引范围 "
          f"{min(m) if m else '-'}..{max(m) if m else '-'}")

# 现在看 m6J 的残留读取
target = "m6J"
m = pools.get(target, {})
reads = [int(x.group(1)) for x in
         re.finditer(rf"\b{re.escape(target)}\[(\d+)\]", src)]
print(f"\n=== {target} 残留 {len(reads)} 次读取")
in_pool = [i for i in reads if i in m]
not_in = [i for i in reads if i not in m]
print(f"  索引在池里: {len(in_pool)}")
print(f"  索引不在池: {len(not_in)}")
if not_in:
    from collections import Counter
    c = Counter(not_in)
    print(f"  不在池的索引（前 10）: {c.most_common(10)}")
    print(f"\n  样例上下文:")
    shown = 0
    for mm in re.finditer(rf"\b{re.escape(target)}\[(\d+)\]", src):
        if int(mm.group(1)) in not_in:
            s = max(0, mm.start() - 100)
            frag = src[s:mm.end() + 80]
            print(f"    ...{frag!r}"[:200])
            shown += 1
            if shown >= 3:
                break

# 是否有局部 var m6J = [...] 覆盖
print(f"\n=== {target} 的声明情况")
for mm in re.finditer(rf"\b{re.escape(target)}\s*=\s*([^;]{{0,40}})", src):
    print(f"  @{mm.start()}: {mm.group(1)[:40]!r}")
