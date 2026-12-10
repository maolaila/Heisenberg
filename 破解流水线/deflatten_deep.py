"""T-10 增强：多轮递归展平（处理"外层展开后露出的内层状态机"）。

之前 flatten_all 只做了固定 8 轮，但每轮只取"最内层"，
外层展开后露出的新内层需要下一轮。
问题是：外层展开后，内层状态机的 `var S=N; for(;S!==E;)` 前缀
在**展开时被打散**（因为块被拼接），所以正则匹配不到。

解法：**先展平最外层**（含所有嵌套），把整个 switch 体整体替换；
然后在拼接后的代码里再找新的平坦块，重复。

关键改动：不要求"最内层"，而是按 start 从大到小处理（内层先），
并且每处理一个就重新扫描全文。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, "C:/Heisenberg/破解流水线")
sys.stdout.reconfigure(encoding="utf-8")

from deflatten import FLAT_RE, flatten_block, strip_state_assignments


def flatten_deep(src: str, max_rounds: int = 60,
                 max_blocks: int = 2000) -> tuple[str, list]:
    """反复扫描，每次处理一个块，直到没有可处理的。"""
    all_blocks = []
    for _ in range(max_rounds):
        hits = list(FLAT_RE.finditer(src))
        if not hits:
            break
        progressed = False
        # 从后往前处理，避免位置失效
        for m in reversed(hits):
            b = flatten_block(src, m)
            if not b or not b.order:
                continue
            flat = b.flat_code
            if not flat.strip():
                continue
            flat = strip_state_assignments(flat, b.state)
            if not flat.strip():
                continue
            src = src[:b.start] + flat + src[b.end:]
            all_blocks.append(b)
            progressed = True
            if len(all_blocks) >= max_blocks:
                break
        if not progressed:
            break
    return src, all_blocks


def main():
    t = Path(r"C:\Heisenberg\破解流水线\re_out\index.2676d.stage2.js")
    if not t.exists():
        t = Path(r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js")
    src = t.read_text(encoding="utf-8", errors="replace")

    before = len(FLAT_RE.findall(src))
    print(f"file: {t.name}  {len(src):,} chars")
    print(f"状态机 before: {before}")

    out, blocks = flatten_deep(src)
    after = len(FLAT_RE.findall(out))
    print(f"状态机 after:  {after}")
    print(f"处理块数: {len(blocks)}")

    # 统计访问覆盖
    full = sum(1 for b in blocks if len(b.order) >= 2)
    print(f"  访问 >=2 个 case 的块: {full}")

    dest = Path(r"C:\Heisenberg\破解流水线\re_out\index.2676d.stage3deep.js")
    dest.write_text(out, encoding="utf-8")
    print(f"\n-> {dest}  ({len(out):,} chars)")

    # 看效果
    i = out.find("globalThis")
    if i > 0:
        print("\n片段:")
        print(out[max(0, i - 200):i + 600].replace("\n", " ")[:760])


if __name__ == "__main__":
    main()
