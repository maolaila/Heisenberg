"""精修内联：把"真池且索引有定义却没替换"的 bug 修掉。

已知 bug 来源：
  inline_all 里 left_spans 用 `(?=[+\-]?=(?!=))` 判定"这是赋值左侧"。
  但 `X[n] === y` 里的 `==` 前会被误判？不会。
  真正的问题是：折叠 `X[dst]+=X[src]` 之后，`X[dst]` 左侧还留着，
  而它已经"没有用了"（值已在池里），应该直接删掉整个赋值语句。

更彻底的做法：
  1. 折叠所有 `X[dst] += X[src];` 和 `X[dst] = X[src];` 为 `;`
  2. 再折叠所有 `X[n] = 'str';` 和 `X[n] = 123;` 为 `;` （种子也不需要了，值已在池里）
  3. 剩下的所有 X[n] 都是读引用，全替换
  这样 left_spans 就不需要了 —— 因为赋值全没了。
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(r"D:\work-jobs\bxs\code\破解流水线")
sys.path.insert(0, str(HERE))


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


SV = r"[A-Za-z_$][\w$]{0,20}"


def full_inline(src: str, log=None) -> tuple[str, list[dict]]:
    """彻底内联：先解析所有池，再删除所有池赋值语句，最后替换所有引用。"""
    decls = set(re.findall(rf"\b({SV})\s*=\s*\[arguments\]", src))
    if not decls:
        return src, []

    # ---- 1. 解析所有池（含数字）
    ops: dict[str, list[tuple[str, int, str, object]]] = defaultdict(list)
    for m in re.finditer(
            rf"\b({SV})\[(\d{{1,4}})\]\s*(\+=|=)\s*"
            rf"(?:(?P<lit>\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')|\1\[(?P<si>\d{{1,4}})\])",
            src):
        name = m.group(1)
        if name not in decls:
            continue
        if m.group("lit") is not None:
            ops[name].append((m.group(3), int(m.group(2)), "lit",
                              m.group("lit")[1:-1]))
        else:
            ops[name].append((m.group(3), int(m.group(2)), "ref",
                              int(m.group("si"))))
    for m in re.finditer(rf"\b({SV})\[(\d{{1,4}})\]\s*=\s*(-?\d+(?:\.\d+)?)\s*;",
                         src):
        if m.group(1) in decls:
            ops[m.group(1)].append(("=", int(m.group(2)), "num", m.group(3)))

    pools: dict[str, dict[int, str]] = {}
    for name, seq in ops.items():
        vals: dict[int, str] = {}
        for _ in range(8):
            progressed = False
            still = []
            for op, dest, kind, payload in seq:
                if kind == "lit":
                    chunk = unescape_js(payload)          # type: ignore[arg-type]
                elif kind == "num":
                    chunk = str(payload)
                else:
                    if payload not in vals:               # type: ignore[operator]
                        still.append((op, dest, kind, payload))
                        continue
                    chunk = vals[payload]                 # type: ignore[index]
                if op == "+=":
                    vals[dest] = vals.get(dest, "") + chunk
                else:
                    vals[dest] = chunk
                progressed = True
            seq = still
            if not seq or not progressed:
                break
        pools[name] = vals

    # ---- 2. 删除所有池的赋值语句（种子 + 链 + 数字）
    cur = src
    before_statements = 0
    for name in decls:
        e = re.escape(name)
        # X[n] += X[m];
        cur, c1 = re.subn(rf"\b{e}\[\d+\]\s*\+=\s*{e}\[\d+\]\s*;", ";", cur)
        # X[n] = X[m];
        cur, c2 = re.subn(rf"\b{e}\[\d+\]\s*=\s*{e}\[\d+\]\s*;", ";", cur)
        # X[n] = "str";
        cur, c3 = re.subn(rf"\b{e}\[\d+\]\s*=\s*[\"'][^\"']*[\"']\s*;", ";", cur)
        # X[n] = 123;
        cur, c4 = re.subn(rf"\b{e}\[\d+\]\s*=\s*-?\d+(?:\.\d+)?\s*;", ";", cur)
        before_statements += c1 + c2 + c3 + c4

    # ---- 3. 替换所有剩余引用（此时都是读取）
    reports = []
    for name in sorted(pools, key=lambda n: -len(re.findall(
            rf"\b{re.escape(n)}\[\d+\]", cur))):
        mapping = pools[name]
        if not mapping:
            continue
        e = re.escape(name)
        refs_before = len(re.findall(rf"\b{e}\[\d+\]", cur))
        if not refs_before:
            continue
        n_rep = 0
        n_left = 0

        def repl(m):
            nonlocal n_rep, n_left
            idx = int(m.group(1))
            if idx in mapping:
                v = mapping[idx]
                n_rep += 1
                if re.fullmatch(r"-?\d+(?:\.\d+)?", v):
                    return v
                s = v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
                return f'"{s}"'
            n_left += 1
            return m.group(0)

        cur = re.sub(rf"\b{e}\[(\d+)\]", repl, cur)
        reports.append({"pool": name, "before": refs_before,
                        "replaced": n_rep, "left": n_left,
                        "size": len(mapping)})
        if log and refs_before >= 20:
            log(f"    {name:10} {refs_before:>5} -> {n_left:<5} "
                f"(池{len(mapping):>3} 替换{n_rep})")

    # ---- 4. 清理连续的 ';;'
    cur = re.sub(r";{2,}", ";", cur)

    if log:
        log(f"  删除池赋值语句 {before_statements} 条")
    return cur, reports


def main() -> int:
    OUT = Path(r"D:\work-jobs\bxs\gamehub-deliver\0495_Boxing_King_Title_Match")
    d = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))

    import subprocess
    import tempfile

    def log(s):
        print(s, flush=True)

    all_ok = True
    for f in d["files"]:
        if f.get("class") != "jscrambler" or f.get("action") != "replaced":
            continue
        p = OUT / "files" / f["path"]
        if not p.exists():
            continue
        src = p.read_text(encoding="utf-8", errors="replace")
        print(f"\n{'='*74}\n{Path(f['path']).name}  {len(src):,}", flush=True)

        out, reps = full_inline(src, log)

        # 语法
        tf = Path(tempfile.gettempdir()) / "_fi.js"
        tf.write_text(out, encoding="utf-8")
        r = subprocess.run(["node", "--check", str(tf)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        ok = r.returncode == 0
        print(f"  语法: {'PASS' if ok else 'FAIL'}", flush=True)
        if not ok:
            print(f"    {(r.stderr or '')[:300]}", flush=True)
            all_ok = False
            continue

        # 判定残留
        left = sum(x["left"] for x in reps)
        print(f"  真池残留: {left}", flush=True)
        if left > 0:
            all_ok = False
            for x in reps:
                if x["left"] > 0:
                    print(f"    {x['pool']:10} 未解 {x['left']}/{x['before']} "
                          f"(池{x['size']})", flush=True)

        p.write_text(out, encoding="utf-8")
        print(f"  已写回 {len(out):,} chars", flush=True)

    print(f"\n{'='*74}\n{'全部达标' if all_ok else '仍有残留'}", flush=True)
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
