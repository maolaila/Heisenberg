"""把 split_cases_fix 的正确实现接回 deflatten.py。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
F = Path(r"C:\Heisenberg\破解流水线\deflatten.py")
t = F.read_text(encoding="utf-8")

NEW = '''def split_cases(body: str) -> dict[int, str]:
    """精确切分 switch 体。

    必须同时追踪 `{}` 和 `()` 深度：`F46(a,b,c)` 这类调用不含 `{}`，
    只追踪 `{}` 会把后续 case 一起吞进来（实测 a2Q 从 128 case 变成 1 个）。
    """
    db = dp = 0
    depths: dict[int, tuple[int, int]] = {}
    i = 0
    n = len(body)
    in_str = None
    while i < n:
        c = body[i]
        depths[i] = (db, dp)
        if in_str:
            if c == "\\\\":
                i += 2
                continue
            if c == in_str:
                in_str = None
        elif c in "'\\"":
            in_str = c
        elif c == "{":
            db += 1
        elif c == "}":
            db -= 1
        elif c == "(":
            dp += 1
        elif c == ")":
            dp -= 1
        i += 1

    positions: list[tuple[int, int, int]] = []
    for m in re.finditer(r"case\\s+(\\d+)\\s*:", body):
        pos = m.start()
        d = depths.get(pos, (-1, -1))
        if d[0] == 0 and d[1] == 0:
            positions.append((pos, int(m.group(1)), m.end()))

    out: dict[int, str] = {}
    for idx, (pos, val, after) in enumerate(positions):
        end = positions[idx + 1][0] if idx + 1 < len(positions) else n
        code = body[after:end].strip()
        code = re.sub(r"\\bbreak\\s*;\\s*$", "", code)
        if val not in out:
            out[val] = code
        else:
            out[val] += code
    return out
'''

m = re.search(r"\ndef split_cases\(body: str\) -> dict\[int, str\]:.*?(?=\ndef find_transition)",
              t, re.S)
if not m:
    print("找不到 split_cases，中止")
    sys.exit(1)
t = t[:m.start()] + NEW + "\n" + t[m.end():]
F.write_text(t, encoding="utf-8")
import py_compile
py_compile.compile(str(F), doraise=True)
print("deflatten.py: split_cases 已替换为精确版")
