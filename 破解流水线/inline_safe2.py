"""inline 最终版：位置感知的替换。

规则：
  - `A09[n] = ...`    -> 左侧保留（它是赋值目标），但整体在后面折叠时处理
  - `A09[n] += A09[m]` -> 整句删成 `;`
  - 其它位置的 A09[n]   -> 替换成 "字面量"

实现：用一个"标记集合"，先算出所有属于"赋值左侧"的 A09 位置，跳过它们。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


def inline_positional(src: str, pool_map: dict[int, str],
                      pool: str = "A09") -> tuple[str, dict]:
    """位置感知替换。先折叠累加，再替换裸引用。"""
    p = re.escape(pool)
    stats = {"folded": 0, "replaced": 0, "left_intact": 0}

    # --- 1) 折叠 `A09[k] += A09[j];`
    def fold_add(m):
        stats["folded"] += 1
        return ";"

    src = re.sub(rf"\b{p}\[\d+\]\s*\+=\s*{p}\[\d+\]\s*;", fold_add, src)

    # --- 2) 折叠 `A09[k] = A09[j];`（纯引用赋值）
    def fold_assign(m):
        stats["folded"] += 1
        return ";"

    src = re.sub(rf"\b{p}\[\d+\]\s*=\s*{p}\[\d+\]\s*;", fold_assign, src)

    # --- 3) 标记所有「赋值左侧」的 A09 位置
    #     形如 A09[n] = / A09[n] += / A09[n]++ / A09[n]--
    left_spans = set()
    for m in re.finditer(rf"\b{p}\[(\d+)\]\s*(?=[+\-]?=(?!=))", src):
        left_spans.add(m.start())

    # --- 4) 替换其余 A09[n]
    out = []
    i = 0
    n = len(src)
    pat = re.compile(rf"\b{p}\[(\d+)\]")
    while i < n:
        m = pat.search(src, i)
        if not m:
            out.append(src[i:])
            break
        out.append(src[i:m.start()])
        idx = int(m.group(1))
        if m.start() in left_spans:
            out.append(m.group(0))            # 左侧不动
            stats["left_intact"] += 1
        elif idx in pool_map:
            s = (pool_map[idx].replace("\\", "\\\\")
                 .replace('"', '\\"').replace("\n", "\\n"))
            out.append(f'"{s}"')
            stats["replaced"] += 1
        else:
            out.append(m.group(0))
        i = m.end()
    return "".join(out), stats


def main() -> int:
    import subprocess
    import tempfile

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from re_pipeline import locate

    p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        r"C:\Heisenberg\破解流水线\re_out\index.2676d.s1.js")
    src = p.read_text(encoding="utf-8", errors="replace")
    loc = locate(src)

    pool_map = {}
    for k, v in (loc.get("pool") or {}).items():
        try:
            idx = int(k)
        except (TypeError, ValueError):
            continue
        if isinstance(v, str) and v and not v.isdigit():
            pool_map[idx] = v

    out, st = inline_positional(src, pool_map)
    print(f"pool={loc.get('pool_name')} {len(pool_map)} 项")
    print(f"折叠 {st['folded']}  替换 {st['replaced']}  左侧保留 {st['left_intact']}")
    print(f"体积 {len(src):,} -> {len(out):,}")

    tmp = Path(tempfile.gettempdir()) / "_inline_chk2.js"
    tmp.write_text(out, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(tmp)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    print("node --check:", "PASS" if r.returncode == 0 else "FAIL")
    if r.returncode != 0:
        print((r.stderr or "")[:400])

    dst = p.with_name(p.stem + ".inline.js")
    dst.write_text(out, encoding="utf-8")
    print("->", dst)
    return 0 if r.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
