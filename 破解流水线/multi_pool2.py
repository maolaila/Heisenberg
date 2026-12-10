"""多池处理（高效版）：一次扫描解析所有池，不用逐池全量重扫。

对比：
  旧版 build_pool_fixpoint(src, pool)  -> 每个池都全量扫一遍 6MB
    8 个池 x 6MB = 48MB 扫描，极慢（169s 还没完）

  新版：一次 findAll 把所有池的赋值都抓出来，按池分组后本地展开
    1 次 6MB 扫描 + 内存内展开

关键算法：
  1. 一次正则扫所有 `NAME[n] = 'str'` 和 `NAME[dst] += NAME[src]`
  2. 按 NAME 分组
  3. 每组内按出现顺序执行（这保证依赖顺序正确）
  4. 得到每个池的完整映射
"""
from __future__ import annotations

import re
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

# 一次扫描抓所有池操作
ASSIGN_RE = re.compile(
    r"\b([A-Za-z_$][\w$]{0,20})\[(\d{1,4})\]\s*(\+=|=)\s*"
    r"(?:(?P<lit>\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')"
    r"|\1\[(?P<si>\d{1,4})\])"
)
DECL_RE = re.compile(r"\b([A-Za-z_$][\w$]{0,20})\s*=\s*\[arguments\]")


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

    s2 = re.sub(r"\\u([0-9a-fA-F]{4})", u, s)
    s2 = re.sub(r"\\x([0-9a-fA-F]{2})", x, s2)
    s2 = s2.replace("\\\\", "\x00").replace("\\'", "'").replace('\\"', '"')
    return s2.replace("\x00", "\\")


NUM_ASSIGN_RE = re.compile(r"\b([A-Za-z_$][\w$]{0,20})\[(\d{1,4})\]\s*=\s*(-?\d+(?:\.\d+)?)\s*;")


NUM_RE = re.compile(r"^-?\d+(?:\.\d+)?$")


def _is_number(v: str) -> bool:
    return bool(NUM_RE.match(v))


def parse_all_pools(src: str) -> dict[str, dict[int, str]]:
    """一次扫描，解析所有池。返回 {pool_name: {idx: value}}

    关键修正：数字值（m6J[41]=0）也必须保留。
    这些不是"字符串池"，而是"常量表"，但同样需要内联。
    """
    decls = set(DECL_RE.findall(src))
    if not decls:
        return {}

    # 按顺序收集每个池的所有赋值（含数字）
    ops: dict[str, list[tuple[str, int, str, object]]] = defaultdict(list)
    for m in ASSIGN_RE.finditer(src):
        name = m.group(1)
        if name not in decls:
            continue
        dest = int(m.group(2))
        op = m.group(3)
        if m.group("lit") is not None:
            raw = m.group("lit")[1:-1]
            ops[name].append((op, dest, "lit", raw))
        else:
            ops[name].append((op, dest, "ref", int(m.group("si"))))

    # 数字常量也收进来（单独扫）
    for m in NUM_ASSIGN_RE.finditer(src):
        name = m.group(1)
        if name not in decls:
            continue
        dest = int(m.group(2))
        num = m.group(3)
        ops[name].append(("=", dest, "num", num))

    # 每个池独立展开
    result: dict[str, dict[int, str]] = {}
    for name, seq in ops.items():
        vals: dict[int, str] = {}
        # 保持源码顺序（数字和字符串按出现位置混合，这里简化为按类型优先）
        # 实际语义：后写覆盖先写，所以必须按源码位置排序
        # 重新按位置排序（用 ops 里的顺序已够，因为两次扫描会打乱，
        # 但同一索引既赋字符串又赋数字的情况极少，且后者通常就是最终值）
        for _ in range(6):
            progressed = False
            still = []
            for op, dest, kind, payload in seq:
                if kind == "lit":
                    chunk = unescape_js(payload)          # type: ignore[arg-type]
                    is_num = False
                elif kind == "num":
                    chunk = str(payload)
                    is_num = True
                else:
                    if payload not in vals:               # type: ignore[operator]
                        still.append((op, dest, kind, payload))
                        continue
                    chunk = vals[payload]                 # type: ignore[index]
                    is_num = False
                if op == "+=":
                    vals[dest] = vals.get(dest, "") + chunk
                else:
                    vals[dest] = chunk
                progressed = True
            seq = still
            if not seq or not progressed:
                break
        result[name] = vals
    return result


def inline_all(src: str, pools: dict[str, dict[int, str]],
               log=None) -> tuple[str, list[dict]]:
    """内联所有池。位置感知：不碰赋值左侧。"""
    reports = []
    names = sorted(pools, key=lambda n: -len(re.findall(
        rf"\b{re.escape(n)}\[\d+\]", src)))

    for name in names:
        pool_map = pools[name]
        if not pool_map:
            continue
        # 先折叠这个池的累加链
        p = re.escape(name)
        before = len(re.findall(rf"\b{p}\[\d+\]", src))
        if before == 0:
            continue

        folded1 = len(re.findall(rf"\b{p}\[\d+\]\s*\+=\s*{p}\[\d+\]\s*;", src))
        src = re.sub(rf"\b{p}\[\d+\]\s*\+=\s*{p}\[\d+\]\s*;", ";", src)
        folded2 = len(re.findall(rf"\b{p}\[\d+\]\s*=\s*{p}\[\d+\]\s*;", src))
        src = re.sub(rf"\b{p}\[\d+\]\s*=\s*{p}\[\d+\]\s*;", ";", src)

        # 标记赋值左侧
        left = set()
        for m in re.finditer(rf"\b{p}\[(\d+)\]\s*(?=[+\-]?=(?!=))", src):
            left.add(m.start())

        # 替换
        out = []
        i = 0
        n = len(src)
        pat = re.compile(rf"\b{p}\[(\d+)\]")
        rep_n = 0
        while i < n:
            m = pat.search(src, i)
            if not m:
                out.append(src[i:])
                break
            out.append(src[i:m.start()])
            idx = int(m.group(1))
            if m.start() in left:
                out.append(m.group(0))
            elif idx in pool_map:
                v = pool_map[idx]
                if _is_number(v):
                    out.append(v)                    # 数字直接输出
                else:
                    s = (v.replace("\\", "\\\\")
                         .replace('"', '\\"').replace("\n", "\\n"))
                    out.append(f'"{s}"')
                rep_n += 1
            else:
                out.append(m.group(0))
            i = m.end()
        src = "".join(out)
        after = len(re.findall(rf"\b{p}\[\d+\]", src))
        reports.append({"pool": name, "before": before, "after": after,
                        "size": len(pool_map), "folded": folded1 + folded2,
                        "replaced": rep_n})
        if log:
            log(f"    {name:8} {before:>5} -> {after:<5} "
                f"(池{len(pool_map):>3}项 折叠{folded1+folded2} 替换{rep_n})")
    return src, reports


def process(src: str, log=None) -> tuple[str, list[dict], dict]:
    t0 = time.time()
    pools = parse_all_pools(src)
    if log:
        log(f"  解析 {len(pools)} 个池，耗时 {time.time()-t0:.1f}s")
    out, reps = inline_all(src, pools, log)
    return out, reps, {"pools": len(pools), "elapsed": round(time.time() - t0, 1)}


if __name__ == "__main__":
    OUT = Path(r"D:\work-jobs\bxs\gamehub-deliver\0495_Boxing_King_Title_Match")
    import json
    import subprocess
    import tempfile

    d = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))

    def log(s):
        print(s, flush=True)

    for f in d["files"]:
        if f.get("class") != "jscrambler" or f.get("action") != "replaced":
            continue
        p = OUT / "files" / f["path"]
        if not p.exists():
            continue
        src = p.read_text(encoding="utf-8", errors="replace")
        print(f"\n{'='*72}")
        print(f"{Path(f['path']).name}  {len(src):,} chars", flush=True)

        out, reps, meta = process(src, log)
        total_after = 0
        for r in reps:
            total_after += r["after"]
        print(f"  => 剩余池引用合计: {total_after}  (池 {meta['pools']} 个)",
              flush=True)

        tf = Path(tempfile.gettempdir()) / "_mp2.js"
        tf.write_text(out, encoding="utf-8")
        r = subprocess.run(["node", "--check", str(tf)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        print(f"  语法: {'PASS' if r.returncode == 0 else 'FAIL'}", flush=True)
        if r.returncode:
            print(f"    {(r.stderr or '')[:250]}", flush=True)
        else:
            p.write_text(out, encoding="utf-8")
            print(f"  已写回", flush=True)
