"""修 full_inline 的语法破坏 bug。

根因：
  full_inline 在【已被 multi_pool2 处理过的文件】上再跑一次。
  而 multi_pool2 已经把种子赋值折叠成 ';' 了。
  full_inline 再删一遍，把 `var X=[arguments]` 也删了（因为正则匹配到 X[n]=... 之外的残留）

  更关键：字符串值里的分号被误伤。
  `X[5] = "a;b";` 被 `X\[n\]\s*=\s*["'][^"']*["']\s*;` 匹配成 `;`，
  但如果字符串里含 `'` 或 `"` 交错，会截断错位。

正确做法：
  **从原始文件重新开始**，一次做完所有事（不该在中间产物上反复加工）。
"""
from __future__ import annotations

import hashlib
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

# ---- 用掩码保护字符串，避免误伤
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
            # 保留引号本身是"代码"，内部是"字符串"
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


SV = r"[A-Za-z_$][\w$]{0,20}"
NUM_RE = re.compile(r"^-?\d+(?:\.\d+)?$")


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


def replace_pool_refs(src: str, name: str, mapping: dict[int, str]) -> tuple[str, int, int]:
    """只替换读取位置（用掩码判断是否在字符串内）。"""
    mask = build_mask(src)
    e = re.escape(name)
    pat = re.compile(rf"\b{e}\[(\d+)\]")
    out = []
    i = 0
    n_rep = 0
    n_left = 0
    for m in pat.finditer(src):
        if not mask[m.start()]:
            continue          # 在字符串里，跳过
        idx = int(m.group(1))
        out.append(src[i:m.start()])
        if idx in mapping:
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


def remove_pool_assignments(src: str, name: str) -> tuple[str, int]:
    """删除池赋值语句（只删语句，不删声明）。用掩码+C 循环实现，避免正则误伤字符串。"""
    mask = build_mask(src)
    e = re.escape(name)
    # 找到所有 X[n] <op> ...; 的位置
    pat = re.compile(rf"\b{e}\[\d+\]\s*(?:\+=|=)\s*[^;]*;")
    spans = []
    for m in pat.finditer(src):
        if not mask[m.start()]:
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


def process_file(obj_path: Path, log) -> tuple[str, dict] | None:
    from unescape_min import unescape_strings_only
    from deflatten_v3 import flatten_all
    from strip_antidebug import find_predicate_usage, neuter

    raw = obj_path.read_text(encoding="utf-8", errors="replace")
    log(f"  原始 {len(raw):,}")

    # 1 unescape
    s1, _ = unescape_strings_only(raw)
    log(f"  unescape {len(s1):,}")

    # 2 解析所有池
    pools = parse_pools(s1)
    log(f"  池 {len(pools)} 个")

    # 3 删池赋值（在 unescape 后、展平前）
    s2 = s1
    removed = 0
    for nm in pools:
        s2, c = remove_pool_assignments(s2, nm)
        removed += c
    log(f"  删除池赋值 {removed} 条")

    # 4 展平
    s3, blocks = flatten_all(s2)
    log(f"  展平 {len(blocks)} 块")

    # 5 反调试
    picks = find_predicate_usage(s3)
    likely = [p for p in picks if p["pred"] != "expr"
              or any(k in (p["args"] or "") for k in ("typeof", "window", "Function"))]
    s4, n_neut = neuter(s3, likely)
    log(f"  反调试剥离 {n_neut}")

    # 6 替换池引用（在展平后做，此时结构已顺序化）
    s5 = s4
    total_rep = 0
    total_left = 0
    for nm, mp in pools.items():
        if not mp:
            continue
        s5, rep, left = replace_pool_refs(s5, nm, mp)
        total_rep += rep
        total_left += left
    log(f"  替换池引用 {total_rep}，残留 {total_left}")

    # 7 语法
    tf = Path(tempfile.gettempdir()) / "_v2.js"
    tf.write_text(s5, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(tf)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    ok = r.returncode == 0
    log(f"  语法 {'PASS' if ok else 'FAIL'}")
    if not ok:
        log(f"    {(r.stderr or '')[:250]}")

    return (s5 if ok else None), {
        "raw": len(raw), "out": len(s5), "pools": len(pools),
        "removed": removed, "blocks": len(blocks),
        "replaced": total_rep, "left": total_left, "syntax": ok,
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
            log(f"缺 {sha[:12]}")
            continue
        print(f"\n{'='*72}\n{url[-66:]}", flush=True)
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
        print(f"  {Path(r['path']).name[:36]:36} "
              f"池{r['pools']:>3} 替换{r['replaced']:>5} 残留{r['left']:>4} "
              f"语法{'OK' if r['syntax'] else 'FAIL'}")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
