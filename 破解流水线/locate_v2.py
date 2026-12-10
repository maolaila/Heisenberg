"""T-09 修复 locate：支持 Jscrambler 真实结构。

实测出的真实结构（index.2676d.js）：

  case 5:
    var A09=[arguments];            <- 池声明（注意：可能出现在任一 case 里）
    A09[7]="F"; A09[3]="U"; ...     <- 种子：双引号或单引号，任意字符
    A09[557]+=A09[76];              <- 链：拼接
    A09[312]=A09[68];               <- 链起点

旧 locate 的 3 个 bug：
  1. 只匹配单引号 `= '...'`，漏掉双引号 -> pool 只剩 3 条
  2. 只找**第一个** `NAME = [arguments]`，但这个池在中间出现（@250517）
  3. 把 `A09[n]` 当成"池元素"，但实际池元素是单/多字符片段，
     需要**先解析全部种子，再按顺序展开链**（链可能引用链）

新做法：
  1. 找所有 `NAME = [arguments]`，测哪个 NAME 有最多 `NAME[n]=` 赋值
  2. 种子：`NAME[n] = "..."` 或 `'...'`（两种引号）
  3. 链：`NAME[dst] = NAME[src]` 和 `NAME[dst] += NAME[src]`，**按出现顺序**累积
  4. 迭代展开，直到收敛（因为链里可能引用另一个链）
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

KNOWN_ANCHORS = [
    "window", "Proxy", "WeakMap", "WeakSet", "JSON", "Error", "NaN",
    "isFinite", "parseInt", "setTimeout", "atob", "decodeURIComponent",
    "performance", "Float32Array", "Uint8ClampedArray", "execArgv",
    "undefined", "function", "return", "prototype", "constructor",
    "Math", "Array", "Object", "String", "Number", "Boolean",
]


def _candidates(src: str) -> list[str]:
    return sorted({m.group(1) for m in
                   re.finditer(r"\b([A-Za-z_$][\w$]{0,20})\s*=\s*\[arguments\]", src)})


def pick_pool(src: str) -> str:
    """选真正的池名：对每个候选，数它有多少次 `NAME[n]=` 或 `NAME[n]+=`。"""
    best, best_n = None, -1
    for name in _candidates(src):
        n = len(re.findall(rf"\b{re.escape(name)}\[\d+\]\s*(?:\+?=)", src))
        if n > best_n:
            best, best_n = name, n
    return best or ""


def parse_assignments(src: str, pool: str) -> list[tuple[str, str, int, int]]:
    """按出现顺序返回 (op, kind, dest_idx, src_idx_or_-1)。

    顺序很关键：`A09[n]` 的值依赖前面已赋的值。
    """
    pat = re.compile(
        rf"\b{re.escape(pool)}\[(\d+)\]\s*(\+=|=)\s*"
        rf"(?:(?P<lit>\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')"
        rf"|{re.escape(pool)}\[(?P<si>\d+)\])"
    )
    out = []
    for m in pat.finditer(src):
        dest = int(m.group(1))
        op = m.group(2)
        if m.group("lit") is not None:
            raw = m.group("lit")[1:-1]
            out.append((op, "lit", dest, raw))
        else:
            out.append((op, "ref", dest, int(m.group("si"))))
    return out


def unescape_js(s: str) -> str:
    def u(m):
        try:
            return chr(int(m.group(1), 16))
        except ValueError:
            return m.group(0)

    def x(m):
        try:
            return chr(int(m.group(1), 16))
        except ValueError:
            return m.group(0)

    s = re.sub(r"\\u([0-9a-fA-F]{4})", u, s)
    s = re.sub(r"\\x([0-9a-fA-F]{2})", x, s)
    s = s.replace("\\\\", "\x00").replace("\\'", "'").replace('\\"', '"')
    return s.replace("\x00", "\\")


def build_pool(src: str, pool: str) -> dict[int, str]:
    """按源码顺序执行赋值（单次线性扫描就能解出，因为 Jscrambler 按依赖顺序写）。"""
    vals: dict[int, str] = {}
    for op, kind, dest, payload in parse_assignments(src, pool):
        if kind == "lit":
            chunk = unescape_js(payload)
        else:
            if payload not in vals:
                continue                       # 引用尚未定义 -> 跳过（第二轮补）
            chunk = vals[payload]
        if op == "+=":
            vals[dest] = vals.get(dest, "") + chunk
        else:
            vals[dest] = chunk
    return vals


def build_pool_fixpoint(src: str, pool: str, rounds: int = 5) -> dict[int, str]:
    """多轮迭代，处理"链引用链且顺序不理想"的情况。"""
    vals: dict[int, str] = {}
    assigns = parse_assignments(src, pool)
    for _ in range(rounds):
        before = dict(vals)
        for op, kind, dest, payload in assigns:
            if kind == "lit":
                chunk = unescape_js(payload)
            else:
                # 已解出就用解出的；否则保留占位
                chunk = vals.get(payload)
                if chunk is None:
                    continue
            if op == "+=":
                vals[dest] = vals.get(dest, "") + chunk
            else:
                vals[dest] = chunk
        if vals == before:
            break
    return vals


def decode_usage(src: str, pool: str, vals: dict[int, str]) -> dict[int, str]:
    """再解一层：函数里 `var x = A09[a]; x += A09[b]; ... return obj[x]` 这种。"""
    out = {}
    # 模式：var X=A09[a]; X+=A09[b]; ... 直到 return
    for m in re.finditer(
            rf"var\s+([A-Za-z_$][\w$]*)\s*=\s*{re.escape(pool)}\[(\d+)\];"
            rf"((?:\s*\1\s*\+=\s*{re.escape(pool)}\[\d+\];)*)", src):
        var, first, rest = m.group(1), int(m.group(2)), m.group(3)
        parts = [vals.get(first, "")]
        for mm in re.finditer(rf"{re.escape(pool)}\[(\d+)\]", rest):
            parts.append(vals.get(int(mm.group(1)), ""))
        joined = "".join(parts)
        if joined and all(parts):
            out[m.start()] = joined
    return out


def main() -> int:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js")
    src = target.read_text(encoding="utf-8", errors="replace")
    print(f"file: {target.name}  {len(src)} chars")

    pool = pick_pool(src)
    print(f"pool: {pool!r}")

    assigns = parse_assignments(src, pool)
    lits = sum(1 for a in assigns if a[1] == "lit")
    refs = len(assigns) - lits
    print(f"assignments: {len(assigns)}  literal={lits} ref={refs}")

    vals = build_pool_fixpoint(src, pool)
    print(f"decoded pool entries: {len(vals)}")

    # 看解出来的东西
    sample = sorted(vals.items())[:15]
    print("\nsample pool:")
    for k, v in sample:
        print(f"  [{k:4}] {v!r}")

    usages = decode_usage(src, pool, vals)
    print(f"\ndecoded usage sites: {len(usages)}")

    all_values = list(vals.values()) + list(usages.values())
    found = [a for a in KNOWN_ANCHORS
             if any(a in v for v in all_values)]
    print(f"\nanchors: {len(found)}/{len(KNOWN_ANCHORS)}")
    print("  found:", found)

    out = Path(__file__).resolve().parent / "re_out" / f"{target.stem}_pool.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({
        "file": str(target),
        "pool": pool,
        "assignments": len(assigns),
        "literal": lits,
        "ref": refs,
        "pool_size": len(vals),
        "usage_sites": len(usages),
        "anchors": found,
        "coverage": f"{len(found)}/{len(KNOWN_ANCHORS)}",
        "pool_dump": {str(k): v for k, v in sorted(vals.items())},
        "usage_dump": {str(k): v for k, v in sorted(usages.items())},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n-> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
