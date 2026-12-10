"""T-10 修复：精确切分 switch 体。

之前 split_cases 只追踪 `{}` 深度，但 case 标签之间的语句里可能有
`F46(a,b,c)` 这种调用，本身不含 `{}`，所以深度一直是 0，
导致把后续 case 也吞进来（只有在嵌套 switch 时才会出错）。

实际 bug 更微妙：真正的原因是 **跨过 `}` 之后 depth 变负**，
或者字符串里出现 "case"。

修正策略：用 **正则找 case 标签**，但要求它前面必须是 `{` 或 `;` 或行首，
并且**排除**在字符串/括号内的情况。用简化的词法扫描。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


def lex_positions(body: str) -> list[tuple[int, int, int]]:
    """返回 [(pos, depth_brace, depth_paren)]，对每个字符。"""
    out = []
    db = dp = 0
    i = 0
    n = len(body)
    in_str = None
    while i < n:
        c = body[i]
        if in_str:
            if c == "\\":
                out.append((i, db, dp))
                i += 2
                continue
            if c == in_str:
                in_str = None
        elif c in "'\"":
            in_str = c
        elif c == "{":
            db += 1
        elif c == "}":
            db -= 1
        elif c == "(":
            dp += 1
        elif c == ")":
            dp -= 1
        out.append((i, db, dp))
        i += 1
    return out


def split_cases(body: str) -> dict[int, str]:
    """精确切分：只认 depth_brace==0 且 depth_paren==0 处的 `case N:`。"""
    depths: dict[int, tuple[int, int]] = {}
    db = dp = 0
    i = 0
    n = len(body)
    in_str = None
    while i < n:
        c = body[i]
        depths[i] = (db, dp)
        if in_str:
            if c == "\\":
                depths[i + 1] = (db, dp) if i + 1 < n else (db, dp)
                i += 2
                continue
            if c == in_str:
                in_str = None
        elif c in "'\"":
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
    for m in re.finditer(r"case\s+(\d+)\s*:", body):
        pos = m.start()
        d = depths.get(pos, (-1, -1))
        if d[0] == 0 and d[1] == 0:
            positions.append((pos, int(m.group(1)), m.end()))

    out: dict[int, str] = {}
    for idx, (pos, val, after) in enumerate(positions):
        end = positions[idx + 1][0] if idx + 1 < len(positions) else n
        code = body[after:end].strip()
        code = re.sub(r"\bbreak\s*;\s*$", "", code)
        if val not in out:
            out[val] = code
        else:
            out[val] += code
    return out


def analyze(target: Path) -> None:
    src = target.read_text(encoding="utf-8", errors="replace")
    FLAT = re.compile(
        r"\bvar\s+([A-Za-z_$][\w$]*)\s*=\s*(\d+)\s*;\s*"
        r"for\s*\(\s*;\s*\1\s*!==\s*(\d+)\s*;\s*\)\s*\{\s*switch\s*\(\s*\1\s*\)\s*\{"
    )
    for m in FLAT.finditer(src):
        print(f"\n=== {m.group(1)} init={m.group(2)} exit={m.group(3)}")
        open_pos = m.end() - 1
        # 花括号配对
        depth = 0
        i = open_pos
        close = -1
        in_str = None
        while i < len(src):
            c = src[i]
            if in_str:
                if c == "\\":
                    i += 2
                    continue
                if c == in_str:
                    in_str = None
            elif c in "'\"":
                in_str = c
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    close = i
                    break
            i += 1
        body = src[open_pos + 1:close]
        cases = split_cases(body)
        print(f"    cases={len(cases)}  labels(sample)={sorted(cases)[:6]}")
        if cases:
            k = sorted(cases)[0]
            print(f"    case {k} len={len(cases[k])}  head={cases[k][:120]!r}")


if __name__ == "__main__":
    t = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js")
    analyze(t)
