"""T-10：控制流展平还原（de-flatten）。

输入：`var S=init; for(;S !== exit;){switch(S){case N: <block>; S=M; break; ...}}`
输出：按实际执行顺序拼接的 <block> 序列。

算法：
  1. 定位每个 `for(;S!==E;)switch(S){...}` 块，正确配对花括号
  2. 把 switch 体切成 case 段（处理嵌套 switch 与字符串里的 case）
  3. 从 S=init 开始，沿 case 的转移推进，记录访问顺序
  4. 遇到 exit 或重复访问（环）就停
  5. 拼接 block，去掉状态变量赋值

只处理**最内层**（先解嵌套，由内向外）。
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path


# ---------------------------------------------------------------- 括号配对
def match_brace(src: str, open_pos: int) -> int:
    """返回与 src[open_pos]=='{' 配对的 '}' 的位置，跳过字符串/注释。"""
    assert src[open_pos] == "{"
    depth = 0
    i = open_pos
    n = len(src)
    while i < n:
        c = src[i]
        if c in "'\"":
            q = c
            i += 1
            while i < n:
                if src[i] == "\\":
                    i += 2
                    continue
                if src[i] == q:
                    break
                i += 1
        elif c == "/" and i + 1 < n:
            if src[i + 1] == "/":
                i = src.find("\n", i)
                if i < 0:
                    return -1
                continue
            if src[i + 1] == "*":
                i = src.find("*/", i)
                if i < 0:
                    return -1
                i += 1
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


FLAT_RE = re.compile(
    r"\bvar\s+([A-Za-z_$][\w$]*)\s*=\s*(\d+)\s*;\s*"
    r"for\s*\(\s*;\s*\1\s*!==\s*(\d+)\s*;\s*\)\s*\{\s*switch\s*\(\s*\1\s*\)\s*\{"
)


@dataclass
class Block:
    start: int          # 'var S=' 起点
    end: int            # for 循环结束 '}' 之后
    state: str
    init: int
    exit: int
    cases: dict[int, str] = field(default_factory=dict)     # 标签 -> 代码
    order: list[int] = field(default_factory=list)
    unresolved: list[str] = field(default_factory=list)

    @property
    def flat_code(self) -> str:
        return "".join(self.cases.get(c, "") for c in self.order)

def split_cases(body: str) -> dict[int, str]:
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


def find_transition(code: str, state: str) -> tuple[int | None, bool]:
    """从 case 代码里找下一个状态。

    返回 (next_state 或 None, is_conditional)
      S = 8;                 -> (8, False)
      S = cond ? 8 : 1;      -> (8, True)   取真分支，标记为条件
      S = s1 === x ? 8 : 1   -> 同上
    找不到 -> (None, False)
    """
    s = re.escape(state)
    # 三元：S = <cond> ? A : B;
    m = re.search(rf"\b{s}\s*=\s*[^;]*?\?\s*(\d+)\s*:\s*(\d+)\s*;", code)
    if m:
        return int(m.group(1)), True
    # 直接：S = N;
    m = re.search(rf"\b{s}\s*=\s*(\d+)\s*;", code)
    if m:
        return int(m.group(1)), False
    return None, False


def flatten_block(src: str, m: re.Match) -> Block | None:
    state = m.group(1)
    init = int(m.group(2))
    exitv = int(m.group(3))
    open_brace = m.end() - 1                     # switch 的 '{'
    close = match_brace(src, open_brace)
    if close < 0:
        return None
    body = src[open_brace + 1:close]

    # for 循环的结束 '}' —— 从 close 往后找第一个 '{' 的配对
    # 结构是 for(...){ switch(...){...} }，所以 close 之后应该是 '}'
    j = close + 1
    while j < len(src) and src[j] in " \t\r\n;":
        j += 1
    end = j + 1 if (j < len(src) and src[j] == "}") else close + 1

    b = Block(start=m.start(), end=end, state=state, init=init, exit=exitv)
    b.cases = split_cases(body)

    cur = init
    seen = set()
    while cur is not None and cur != exitv and cur not in seen:
        seen.add(cur)
        code = b.cases.get(cur)
        if code is None:
            b.unresolved.append(f"missing case {cur}")
            break
        b.order.append(cur)
        nxt, cond = find_transition(code, state)
        if nxt is None:
            # 可能是 return/throw 结尾
            break
        cur = nxt
    return b


def strip_state_assignments(code: str, state: str) -> str:
    code = re.sub(rf"\b{re.escape(state)}\s*=\s*\d+\s*;", "", code)
    code = re.sub(rf"\b{re.escape(state)}\s*=\s*[^;]*?\?\s*\d+\s*:\s*\d+\s*;", "", code)
    return code


def flatten_all(src: str, max_rounds: int = 8) -> tuple[str, list[Block]]:
    """反复解最内层，直到没有展平块。"""
    all_blocks: list[Block] = []
    for _ in range(max_rounds):
        hits = list(FLAT_RE.finditer(src))
        if not hits:
            break
        # 取最内层：start 最大、且不被其它块包含
        blocks = [b for b in (flatten_block(src, m) for m in hits) if b]
        if not blocks:
            break
        # 最内层 = 没有其它块在其区间内
        innermost = []
        for b in blocks:
            if not any(o is not b and b.start <= o.start and o.end <= b.end
                       and (o.end - o.start) < (b.end - b.start) for o in blocks):
                innermost.append(b)
        if not innermost:
            innermost = blocks[:1]
        innermost.sort(key=lambda b: -b.start)
        changed = False
        for b in innermost:
            flat = b.flat_code
            if not flat:
                continue
            flat = strip_state_assignments(flat, b.state)
            if flat.strip():
                src = src[:b.start] + flat + src[b.end:]
                all_blocks.append(b)
                changed = True
        if not changed:
            break
    return src, all_blocks


def main() -> int:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js")
    outdir = Path(__file__).resolve().parent / "re_out"
    outdir.mkdir(exist_ok=True)

    src = target.read_text(encoding="utf-8", errors="replace")
    print(f"input: {target.name}  {len(src)} chars")

    before_flat = len(FLAT_RE.findall(src))
    print(f"flatten blocks before: {before_flat}")

    flat, blocks = flatten_all(src)
    after_flat = len(FLAT_RE.findall(flat))
    print(f"flatten blocks after:  {after_flat}")
    print(f"processed blocks: {len(blocks)}")
    for b in blocks:
        print(f"  {b.state}: init={b.init} exit={b.exit} "
              f"cases={len(b.cases)} visited={len(b.order)} "
              f"unresolved={b.unresolved[:1]}")

    out = outdir / f"{target.stem}.deflat.js"
    out.write_text(flat, encoding="utf-8")
    print(f"\n-> {out}  ({len(flat)} chars, "
          f"{100 - len(flat) * 100 // max(1, len(src))}% 缩减)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
