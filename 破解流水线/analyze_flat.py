"""T-10：分析控制流平坦化的真实结构。

目标形态（Jscrambler 典型）：
    var S = 7;                        // 初始状态
    for (; S !== 4; ) {               // 4 = 退出状态
      switch (S) {
        case 7: <block>; S = 8; break;
        case 8: <block>; S = 1; break;
        ...
        case 1: <block>; S = 4; break;
      }
    }

还原 = 从 S=7 开始，沿着每块的 `S = X` 走，按访问顺序串起 <block>。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
SRC = Path(r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js")
src = SRC.read_text(encoding="utf-8", errors="replace")

print("=== 1. 找所有 for(;X !== N;){switch(X) 形态")
pat = re.compile(
    r"var\s+([A-Za-z_$][\w$]*)\s*=\s*(\d+)\s*;\s*"
    r"for\s*\(\s*;\s*\1\s*!==\s*(\d+)\s*;\s*\)\s*\{\s*switch\s*\(\s*\1\s*\)\s*\{"
)
hits = list(pat.finditer(src))
print(f"    找到 {len(hits)} 个展平块")
for i, m in enumerate(hits[:8]):
    print(f"    [{i}] var {m.group(1)}={m.group(2)}, exit={m.group(3)}, @{m.start()}")

print("\n=== 2. 其他形态（while / do-while / 无 for）")
for p, name in [
    (r"for\s*\(\s*;\s*([A-Za-z_$][\w$]*)\s*!==\s*\d+\s*;\s*\)\s*\{\s*switch\s*\(\s*\1",
     "for(;X!==N;)switch(X)"),
    (r"while\s*\(\s*([A-Za-z_$][\w$]*)\s*!==\s*\d+\s*\)\s*\{\s*switch\s*\(\s*\1",
     "while(X!==N)switch(X)"),
    (r"switch\s*\(\s*([A-Za-z_$][\w$]*)\s*\)\s*\{",
     "bare switch(X)"),
]:
    n = len(re.findall(p, src))
    print(f"    {name:32} {n}")

print("\n=== 3. 第一个展平块的完整片段（前 1400 字符）")
if hits:
    m = hits[0]
    start = m.start()
    print(src[start:start + 1400])

print("\n" + "=" * 70)
print("=== 4. 状态转移的写法统计")
# case N: ... X = M; break;
state_pats = {
    "X=M;break;": r"([A-Za-z_$][\w$]*)\s*=\s*(\d+)\s*;\s*break\s*;",
    "X=M": r"([A-Za-z_$][\w$]*)\s*=\s*(\d+)\s*;",
    "X=M?A:B": r"([A-Za-z_$][\w$]*)\s*=\s*[^;]{0,40}\?\s*(\d+)\s*:\s*(\d+)",
}
for name, p in state_pats.items():
    print(f"    {name:12} {len(re.findall(p, src))}")

print("\n=== 5. case 标签的连续分布（看是否每个 case 都有）")
labels = re.findall(r"\bcase\s+(\d+)\s*:", src)
print(f"    总 case 数 {len(labels)}，不同值 {len(set(labels))}，最大 {max(map(int, labels)) if labels else 0}")
