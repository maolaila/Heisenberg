"""修正残差判定 + 修真实 bug。

真实情况（从上一步诊断）：
  k96 池0项 引用560次  -> 它不是池，是普通数组（X=[] 无 var）
  V0i 池3项 引用10次   -> 池被识别错（可能是同名遮蔽）
  真bug 判定要更严

正确判据：
  一个变量是"字符串池"当且仅当：
    1. 有 X = [arguments] 声明
    2. 且有 X[n] = 'str' 形式的赋值（至少 3 个不同索引）
  否则它只是普通数组，不该替换、不该计入残差。

对于"真池但索引在池里却没替换"（真 bug），原因只有一个：
  内联时 left_spans 误把右侧也标成左侧（正则 (?=[+\-]?=(?!=)) 太宽）
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(r"D:\work-jobs\bxs\code\破解流水线")
sys.path.insert(0, str(HERE))


def is_real_pool(src: str, name: str) -> tuple[bool, int]:
    """判定是否真字符串池。返回 (是否, 种子数)"""
    decl = len(re.findall(rf"\b{re.escape(name)}\s*=\s*\[arguments\]", src))
    if not decl:
        return False, 0
    # 不同索引的字符串赋值
    idx = set()
    for m in re.finditer(rf"\b{re.escape(name)}\[(\d+)\]\s*=\s*[\"']", src):
        idx.add(m.group(1))
    return len(idx) >= 3, len(idx)


def main() -> int:
    OUT = Path(r"D:\work-jobs\bxs\gamehub-deliver\0495_Boxing_King_Title_Match")
    d = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))

    all_ok = True
    for f in d["files"]:
        if f.get("class") != "jscrambler" or f.get("action") != "replaced":
            continue
        p = OUT / "files" / f["path"]
        if not p.exists():
            continue
        src = p.read_text(encoding="utf-8", errors="replace")
        print(f"\n{'='*74}\n{Path(f['path']).name}  {len(src):,}")

        # 收集所有 X[n] 的候选变量
        cands = set()
        for m in re.finditer(r"\b([A-Za-z_$][\w$]{0,20})\[\d+\]", src):
            cands.add(m.group(1))

        real_pools = []
        for name in cands:
            ok, seeds = is_real_pool(src, name)
            if ok:
                real_pools.append((name, seeds))

        print(f"  真字符串池: {len(real_pools)} 个")
        tot_resid = 0
        for name, seeds in sorted(real_pools, key=lambda x: -x[1]):
            refs = len(re.findall(rf"\b{re.escape(name)}\[\d+\]", src))
            if refs:
                print(f"    {name:10} 池{seeds:>3}项  残留{refs:>4} 次")
                tot_resid += refs

        print(f"  => 真池残留合计: {tot_resid}")
        if tot_resid > 0:
            all_ok = False

    print(f"\n{'='*74}")
    print(f"判定: {'全部达标（真池残留 0）' if all_ok else '仍有残留，需继续修'}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
