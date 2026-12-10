"""判定：残留的池引用，是"真没解出"还是"故意保留"。

标准要求 pool_calls = 0。
但有些 X[n] 根本不是字符串池，而是：
  A. 函数局部数组（var a=[]; a[0]=...）  <- 不该替换
  B. arguments 访问（arguments[0]）       <- 不该替换
  C. 真池但索引未定义                     <- 我们的 bug

只有 C 是需要修的。A/B 应该从统计里排除。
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
from multi_pool2 import parse_all_pools

OUT = Path(r"D:\work-jobs\bxs\gamehub-deliver\0495_Boxing_King_Title_Match")
d = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))

for f in d["files"]:
    if f.get("class") != "jscrambler" or f.get("action") != "replaced":
        continue
    p = OUT / "files" / f["path"]
    if not p.exists():
        continue
    src = p.read_text(encoding="utf-8", errors="replace")
    print(f"\n{'='*74}\n{Path(f['path']).name}  {len(src):,}")

    pools = parse_all_pools(src)
    total_resid = 0
    real_bug = 0
    local_arr = 0
    no_def = 0

    for name, mapping in pools.items():
        refs = [(int(m.group(1)), m.start())
                for m in re.finditer(rf"\b{re.escape(name)}\[(\d+)\]", src)]
        if not refs:
            continue
        total_resid += len(refs)
        # 分类：索引在池里（说明没替换成功 - bug）、不在池里
        in_pool = [i for i, _ in refs if i in mapping]
        not_in = [i for i, _ in refs if i not in mapping]

        # 检查这个 "池" 是否其实是局部数组（有 var X = [] 或 X = []）
        is_local = bool(re.search(
            rf"\b(?:var|let|const)\s+{re.escape(name)}\s*=\s*\[", src))
        is_args = name == "arguments"

        if is_local or is_args:
            local_arr += len(refs)
            kind = "局部数组/arguments（不该算）"
        elif in_pool:
            real_bug += len(in_pool)
            kind = f"**真 bug** 在池却被保留 {len(in_pool)}"
        else:
            no_def += len(not_in)
            kind = f"索引无定义（保留合理）"

        if len(refs) >= 20 or in_pool:
            print(f"  {name:10} 残留{len(refs):>4} 池{len(mapping):>3} "
                  f"在池{len(in_pool):>3} 无定义{len(not_in):>3}  {kind}")

    print(f"\n  --- 分类合计")
    print(f"    总残留: {total_resid}")
    print(f"    真 bug（该替换没替换）: {real_bug}")
    print(f"    局部数组/arguments: {local_arr}")
    print(f"    索引无定义（合理保留）: {no_def}")
