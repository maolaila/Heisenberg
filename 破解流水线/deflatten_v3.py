"""T-10 最终版：支持所有状态变量形态。

实测到的三种：
  1. var S = N;      for(;S !== E;)          <- 变量
  2. S[1] = N;       for(;S[1] !== E;)       <- 数组元素（Jscrambler 常用）
  3. 参数传入         for(;S !== E;)          <- 少见

正则要覆盖 `NAME` 和 `NAME[数字]`。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

# 状态变量：NAME 或 NAME[digits]
SV = r"(?:[A-Za-z_$][\w$]*(?:\[\d+\])?)"

# 位置 1：var S=N;   位置 2：S=N;（非 var，可能是数组元素或已声明变量）
FLAT_RES = [
    # var S=7; for(;S !== 4;){switch(S){
    re.compile(rf"\bvar\s+({SV})\s*=\s*(\d+)\s*;\s*"
               rf"for\s*\(\s*;\s*\1\s*!==\s*(\d+)\s*;\s*\)\s*\{{\s*switch\s*\(\s*\1\s*\)\s*\{{"),
    # S=7; for(;S !== 4;){switch(S){   （S 可能是 a2[1]）
    re.compile(rf"\b({SV})\s*=\s*(\d+)\s*;\s*"
               rf"for\s*\(\s*;\s*\1\s*!==\s*(\d+)\s*;\s*\)\s*\{{\s*switch\s*\(\s*\1\s*\)\s*\{{"),
]


def match_brace(src: str, open_pos: int) -> int:
    assert src[open_pos] == "{"
    depth = 0
    i = open_pos
    n = len(src)
    in_str = None
    while i < n:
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
                return i
        i += 1
    return -1


def split_cases(body: str) -> dict[int, str]:
    db = dp = 0
    depths: dict[int, tuple[int, int]] = {}
    i = 0
    n = len(body)
    in_str = None
    while i < n:
        c = body[i]
        depths[i] = (db, dp)
        if in_str:
            if c == "\\":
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

    positions = []
    for m in re.finditer(r"case\s+(\d+)\s*:", body):
        d = depths.get(m.start(), (-1, -1))
        if d[0] == 0 and d[1] == 0:
            positions.append((m.start(), int(m.group(1)), m.end()))

    out: dict[int, str] = {}
    for idx, (pos, val, after) in enumerate(positions):
        end = positions[idx + 1][0] if idx + 1 < len(positions) else n
        code = body[after:end].strip()
        code = re.sub(r"\bbreak\s*;\s*$", "", code)
        out[val] = out.get(val, "") + code
    return out


def find_transition(code: str, state: str) -> int | None:
    s = re.escape(state)
    m = re.search(rf"(?:^|[;{{])\s*{s}\s*=\s*[^;]*?\?\s*(\d+)\s*:\s*(\d+)\s*;", code)
    if m:
        return int(m.group(1))
    m = re.search(rf"(?:^|[;{{])\s*{s}\s*=\s*(\d+)\s*;", code)
    if m:
        return int(m.group(1))
    return None


def strip_state(code: str, state: str) -> str:
    s = re.escape(state)
    code = re.sub(rf"(?:^|[;{{])\s*{s}\s*=\s*[^;]*?\?\s*\d+\s*:\s*\d+\s*;", ";", code)
    code = re.sub(rf"(?:^|[;{{])\s*{s}\s*=\s*\d+\s*;", ";", code)
    return code


def flatten_all(src: str, max_blocks: int = 3000) -> tuple[str, list]:
    all_blocks = []
    for _ in range(400):
        found = None
        for pat in FLAT_RES:
            ms = list(pat.finditer(src))
            if ms:
                found = ms[-1]              # 从后往前
                break
        if not found:
            break

        state, init, exitv = found.group(1), int(found.group(2)), int(found.group(3))
        open_brace = found.end() - 1
        close = match_brace(src, open_brace)
        if close < 0:
            break
        body = src[open_brace + 1:close]
        cases = split_cases(body)

        cur, order, seen = init, [], set()
        while cur is not None and cur != exitv and cur not in seen:
            seen.add(cur)
            code = cases.get(cur)
            if code is None:
                break
            order.append(cur)
            cur = find_transition(code, state)

        if not order:
            break
        flat = "".join(cases[c] for c in order)
        flat = strip_state(flat, state)
        if not flat.strip():
            break

        # for 循环结束
        j = close + 1
        while j < len(src) and src[j] in " \t\r\n;":
            j += 1
        end = j + 1 if (j < len(src) and src[j] == "}") else close + 1

        src = src[:found.start()] + flat + src[end:]
        all_blocks.append({"state": state, "init": init, "exit": exitv,
                           "cases": len(cases), "visited": len(order),
                           "order": order})
        if len(all_blocks) >= max_blocks:
            break
    return src, all_blocks


def main():
    t = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        r"C:\Heisenberg\破解流水线\re_out\index.2676d.stage2.js")
    src = t.read_text(encoding="utf-8", errors="replace")
    print(f"file: {t.name}  {len(src):,} chars")

    def count(s):
        return sum(len(p.findall(s)) for p in FLAT_RES)

    print(f"状态机 before: {count(src)}")
    out, blocks = flatten_all(src)
    print(f"状态机 after:  {count(out)}")
    print(f"处理块数: {len(blocks)}")
    full = sum(1 for b in blocks if b["visited"] >= 2)
    print(f"  访问 >=2 case: {full}")
    print(f"  覆盖全部 case: {sum(1 for b in blocks if b['visited'] == b['cases'])}")

    dest = t.with_name(t.stem + ".deep.js")
    dest.write_text(out, encoding="utf-8")
    print(f"\n-> {dest}  ({len(out):,} chars)")

    i = out.find("globalThis")
    if i > 0:
        print("\n片段（应是完全可读的）:")
        print(out[max(0, i - 160):i + 480].replace("\n", " ")[:640])


if __name__ == "__main__":
    main()
