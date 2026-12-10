"""inline 修正：先折叠 `X[k]=A09[a]; X[k]+=A09[b]; ...` 再替换。

问题：直接把 A09[n] 换成 "字面量"，遇到 `A09[557]+=A09[76]` 会变成
`"x"+="y"`，而字符串字面量不能 +=，语法就坏了。

正确做法：
  1. 先识别 `A09[k] = A09[a]; A09[k] += A09[b]; ...` 这种**相邻**的累加链
     （这些在池初始化里，已经由 build_pool_fixpoint 解出来了）
  2. 把 `A09[k] += A09[b]` 整句删掉（因为 k 的最终值已算进 pool）
  3. 再对**剩余**的 A09[n] 引用做字面量替换
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


def fold_pool_accumulation(src: str, pool: str = "A09") -> tuple[str, int]:
    """删除 `A09[k] += A09[j];` 与紧跟的 `A09[k] = A09[j];`（池初始化在别处已完成）。

    注意：只删"右侧是 A09[数字]"的形式，不删 "A09[k] = A09[j]()" 这种调用。
    """
    p = re.escape(pool)
    n = 0

    # A09[k] += A09[j];
    src, c1 = re.subn(rf"\b{p}\[\d+\]\s*\+=\s*{p}\[\d+\]\s*;", ";", src)
    # A09[k] = A09[j];   （右侧只有裸引用）
    src, c2 = re.subn(rf"\b{p}\[\d+\]\s*=\s*{p}\[\d+\]\s*;", ";", src)
    n = c1 + c2
    return src, n


def inline_safe(src: str, loc: dict, pool: str = "A09") -> tuple[str, int, int]:
    """先折叠累加链，再替换。返回 (新源码, 折叠数, 替换数)。"""
    pool_map = loc.get("pool") or {}
    mapping: dict[int, str] = {}
    for k, v in pool_map.items():
        try:
            idx = int(k)
        except (TypeError, ValueError):
            continue
        if isinstance(v, str) and v and not v.isdigit():
            mapping[idx] = v

    # 1) 折叠累加
    folded, n_fold = fold_pool_accumulation(src, pool)

    # 2) 替换（此时不应再有 += 右侧是 A09 的情况）
    n = 0

    def repl(m):
        nonlocal n
        idx = int(m.group(1))
        if idx in mapping:
            s = (mapping[idx].replace("\\", "\\\\")
                 .replace('"', '\\"').replace("\n", "\\n"))
            n += 1
            return f'"{s}"'
        return m.group(0)

    out = re.sub(rf"\b{re.escape(pool)}\[(\d+)\]", repl, folded)
    return out, n_fold, n


def main() -> int:
    import subprocess
    import tempfile

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from re_pipeline import locate

    p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        r"C:\Heisenberg\破解流水线\re_out\index.2676d.s1.js")
    src = p.read_text(encoding="utf-8", errors="replace")
    loc = locate(src)
    print(f"pool: {loc.get('pool_name')}  {len(loc.get('pool', {}))} 项")

    out, nf, ni = inline_safe(src, loc)
    print(f"折叠 {nf} 处累加链，替换 {ni} 处池引用")
    print(f"体积 {len(src):,} -> {len(out):,}")

    tmp = Path(tempfile.gettempdir()) / "_inline_chk.js"
    tmp.write_text(out, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(tmp)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    print("node --check:", "PASS" if r.returncode == 0 else "FAIL")
    if r.returncode != 0:
        print((r.stderr or "")[:500])

    dst = p.with_name(p.stem + ".inline.js")
    dst.write_text(out, encoding="utf-8")
    print("->", dst)
    return 0 if r.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
