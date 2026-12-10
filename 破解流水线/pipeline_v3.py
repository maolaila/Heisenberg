"""修 pipeline_v2 的致命顺序错误 + 状态变量保护。

错误链（实测导致 syntax FAIL）：
  c3[7]=4; 与 for(;c3[7]!==3;){switch(c3[7]){case 2:...c3[7]=2;...}} 共存
  我【先删赋值、后展平】-> 展平器看不到 c3[7]=4，状态机无法追踪 -> 崩

正确顺序（必须）：
  1 unescape
  2 deflatten（需要原始结构，状态机才能追踪）
  3 pool inline（此时状态机已是顺序代码，池引用只剩纯读取）
  4 antidebug

额外保护：
  展平残留的状态机里，状态变量【绝不能内联】。
  判定：出现在 for(;X!==N;) / switch(X) 里的 X，其所有 n 都跳过。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

BASE = Path(r"D:\gamehub-calc\vendor-capture\jili")
OUT = Path(r"D:\work-jobs\bxs\gamehub-deliver\0495_Boxing_King_Title_Match")

SV = r"[A-Za-z_$][\w$]{0,20}"
NUM_RE = re.compile(r"^-?\d+(?:\.\d+)?$")


def build_mask(src: str) -> bytearray:
    n = len(src)
    m = bytearray(b"1" * n)
    i = 0
    while i < n:
        c = src[i]
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            j = n if j < 0 else j
            for k in range(i, j):
                m[k] = 0
            i = j
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i)
            j = n if j < 0 else j + 2
            for k in range(i, min(j, n)):
                m[k] = 0
            i = j
            continue
        if c in "'\"":
            q = c
            j = i + 1
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == q:
                    j += 1
                    break
                if src[j] in "\r\n":
                    break
                j += 1
            for k in range(i, min(j, n)):
                m[k] = 0
            i = j
            continue
        i += 1
    return m


def unescape_js(s: str) -> str:
    def u(mm):
        try:
            return chr(int(mm.group(1), 16))
        except ValueError:
            return mm.group(0)

    def x(mm):
        try:
            return chr(int(mm.group(1), 16))
        except ValueError:
            return mm.group(0)

    s2 = re.sub(r"\\u([0-9a-fA-F]{4})", u, s)
    s2 = re.sub(r"\\x([0-9a-fA-F]{2})", x, s2)
    s2 = s2.replace("\\\\", "\x00").replace("\\'", "'").replace('\\"', '"')
    return s2.replace("\x00", "\\")


def parse_pools(src: str) -> dict[str, dict[int, str]]:
    decls = set(re.findall(rf"\b({SV})\s*=\s*\[arguments\]", src))
    if not decls:
        return {}
    ops: dict[str, list] = defaultdict(list)
    for m in re.finditer(
            rf"\b({SV})\[(\d{{1,4}})\]\s*(\+=|=)\s*"
            rf"(?:(?P<lit>\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')|\1\[(?P<si>\d{{1,4}})\])",
            src):
        nm = m.group(1)
        if nm not in decls:
            continue
        if m.group("lit") is not None:
            ops[nm].append((m.group(3), int(m.group(2)), "lit",
                            m.group("lit")[1:-1]))
        else:
            ops[nm].append((m.group(3), int(m.group(2)), "ref",
                            int(m.group("si"))))
    for m in re.finditer(rf"\b({SV})\[(\d{{1,4}})\]\s*=\s*(-?\d+(?:\.\d+)?)\s*;",
                         src):
        if m.group(1) in decls:
            ops[m.group(1)].append(("=", int(m.group(2)), "num", m.group(3)))

    pools: dict[str, dict[int, str]] = {}
    for nm, seq in ops.items():
        vals: dict[int, str] = {}
        for _ in range(8):
            prog = False
            still = []
            for op, dest, kind, payload in seq:
                if kind == "lit":
                    chunk = unescape_js(payload)
                elif kind == "num":
                    chunk = str(payload)
                else:
                    if payload not in vals:
                        still.append((op, dest, kind, payload))
                        continue
                    chunk = vals[payload]
                if op == "+=":
                    vals[dest] = vals.get(dest, "") + chunk
                else:
                    vals[dest] = chunk
                prog = True
            seq = still
            if not seq or not prog:
                break
        pools[nm] = vals
    return pools


def find_state_vars(src: str) -> set[tuple[str, str]]:
    """找出 (变量名, 索引) 组合，这些是状态机变量，绝不能内联。"""
    out: set[tuple[str, str]] = set()
    # for(;X[n]!==N;)  或  switch(X[n])
    for m in re.finditer(rf"for\s*\(\s*;\s*({SV})\[(\d+)\]\s*!==\s*\d+\s*;", src):
        out.add((m.group(1), m.group(2)))
    for m in re.finditer(rf"switch\s*\(\s*({SV})\[(\d+)\]\s*\)", src):
        out.add((m.group(1), m.group(2)))
    # 也保护 X[n] = 数字 的形式（状态赋值）
    for m in re.finditer(rf"\b({SV})\[(\d+)\]\s*=\s*\d+\s*;", src):
        out.add((m.group(1), m.group(2)))
    return out


def inline_positional(src: str, name: str, mapping: dict[int, str],
                      protected: set[str]) -> tuple[str, int, int]:
    """只替换读取位置；protected 里的索引跳过；赋值 LHS 跳过。"""
    mask = build_mask(src)
    e = re.escape(name)
    # 赋值 LHS 位置
    lhs = set()
    for m in re.finditer(rf"\b{e}\[(\d+)\]\s*(?=[+\-]?=(?!=))", src):
        if mask[m.start()]:
            lhs.add(m.start())

    out = []
    i = 0
    n_rep = 0
    n_left = 0
    for m in re.finditer(rf"\b{e}\[(\d+)\]", src):
        if not mask[m.start()]:
            continue
        idx_s = m.group(1)
        idx = int(idx_s)
        out.append(src[i:m.start()])
        if m.start() in lhs:
            out.append(m.group(0))
        elif idx_s in protected:
            out.append(m.group(0))
            n_left += 1
        elif idx in mapping:
            v = mapping[idx]
            if NUM_RE.match(v):
                out.append(v)
            else:
                s = v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
                out.append(f'"{s}"')
            n_rep += 1
        else:
            out.append(m.group(0))
            n_left += 1
        i = m.end()
    out.append(src[i:])
    return "".join(out), n_rep, n_left


def remove_pool_assignments(src: str, name: str,
                            protected: set[str]) -> tuple[str, int]:
    """删除池赋值语句，但保留 protected 的索引。"""
    mask = build_mask(src)
    e = re.escape(name)
    pat = re.compile(rf"\b{e}\[(\d+)\]\s*(?:\+=|=)\s*[^;]*;")
    spans = []
    for m in pat.finditer(src):
        if not mask[m.start()]:
            continue
        if m.group(1) in protected:
            continue
        spans.append((m.start(), m.end()))
    if not spans:
        return src, 0
    out = []
    prev = 0
    for s, e2 in spans:
        out.append(src[prev:s])
        prev = e2
    out.append(src[prev:])
    return "".join(out), len(spans)


def process_file(obj: Path, log) -> tuple[str | None, dict]:
    from unescape_min import unescape_strings_only
    from deflatten_v3 import flatten_all
    from strip_antidebug import find_predicate_usage, neuter

    raw = obj.read_text(encoding="utf-8", errors="replace")
    log(f"  原始 {len(raw):,}")

    # 1 unescape
    s1, _ = unescape_strings_only(raw)

    # 2 deflatten（先做！需要原始结构）
    s2, blocks = flatten_all(s1)
    log(f"  展平 {len(blocks)} 块")

    # 3 解析池（在展平后的代码上）
    pools = parse_pools(s2)
    log(f"  池 {len(pools)} 个")

    # 4 保护状态变量
    protected = find_state_vars(s2)
    log(f"  保护状态变量 {len(protected)} 处")

    # 5 删池赋值（跳过 protected）
    s3 = s2
    removed = 0
    for nm in pools:
        prot_idx = {i for (n, i) in protected if n == nm}
        s3, c = remove_pool_assignments(s3, nm, prot_idx)
        removed += c
    log(f"  删除池赋值 {removed} 条")

    # 6 替换引用（跳过 protected）
    s4 = s3
    rep_n = 0
    left_n = 0
    for nm, mp in pools.items():
        if not mp:
            continue
        prot_idx = {i for (n, i) in protected if n == nm}
        s4, r, l = inline_positional(s4, nm, mp, prot_idx)
        rep_n += r
        left_n += l
    log(f"  替换 {rep_n}，残留 {left_n}")

    # 7 antidebug
    picks = find_predicate_usage(s4)
    likely = [p for p in picks if p["pred"] != "expr"
              or any(k in (p["args"] or "") for k in ("typeof", "window", "Function"))]
    s5, n_neut = neuter(s4, likely)
    log(f"  反调试 {n_neut}")

    # 8 清多余分号
    s5 = re.sub(r";{2,}", ";", s5)

    # 9 语法
    tf = Path(tempfile.gettempdir()) / "_v3.js"
    tf.write_text(s5, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(tf)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    ok = r.returncode == 0
    log(f"  语法 {'PASS' if ok else 'FAIL'}")
    if not ok:
        log(f"    {(r.stderr or '')[:200]}")

    return (s5 if ok else None), {
        "pools": len(pools), "blocks": len(blocks), "removed": removed,
        "replaced": rep_n, "left": left_n, "syntax": ok,
        "protected": len(protected),
    }


def main() -> int:
    d = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))

    def log(s):
        print(s, flush=True)

    results = []
    for f in d["files"]:
        if f.get("class") != "jscrambler" or f.get("action") != "replaced":
            continue
        url = f["path"]
        sha = f["original_sha256"]
        obj = BASE / "objects" / sha[:2] / sha
        if not obj.exists():
            continue
        print(f"\n{'='*72}\n{url[-64:]}", flush=True)
        out, meta = process_file(obj, log)
        if out is None:
            log("  !! 语法失败，保留原状")
            continue
        dst = OUT / "files" / url
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(out, encoding="utf-8")
        results.append({"path": url, **meta})

    print(f"\n{'='*72}")
    ok = sum(1 for r in results if r["syntax"])
    print(f"成功 {ok}/{len(results)}")
    for r in results:
        print(f"  {Path(r['path']).name[:34]:34} 池{r['pools']:>3} "
              f"替换{r['replaced']:>5} 残留{r['left']:>4} "
              f"保护{r['protected']:>3} {'OK' if r['syntax'] else 'FAIL'}")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
