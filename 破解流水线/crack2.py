"""T-11/T-12：完整流水线（带语法门禁）。

每个阶段后都跑 `node --check`。语法不过就停止，报告卡在哪一阶段。

阶段：
  0 raw
  1 unescape（只解字符串，正则原样）
  2 inline（A09[n] -> "字面量"）
  3 deflatten（状态机 -> 顺序块）
  4 antidebug（条件转移直通 + prelude）

用法: python crack2.py <input.js>
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def syntax_ok(src: str) -> tuple[bool, str]:
    f = Path(tempfile.gettempdir()) / f"_bxs_chk_{abs(hash(src)) & 0xffff}.js"
    f.write_text(src, encoding="utf-8")
    try:
        r = subprocess.run(["node", "--check", str(f)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=120)
        err = "" if r.returncode == 0 else (r.stderr or "")[-400:]
        return r.returncode == 0, err
    finally:
        f.unlink(missing_ok=True)


def metrics(src: str) -> dict:
    return {
        "chars": len(src),
        "switch": src.count("switch"),
        "case": len(re.findall(r"\bcase\s+\d+\s*:", src)),
        "state_loops": len(re.findall(
            r"for\s*\(\s*;\s*[A-Za-z_$][\w$]*(?:\[\d+\])?\s*!==\s*\d+\s*;\s*\)", src)),
        "unic": len(re.findall(r"\\u[0-9a-fA-F]{4}", src)),
        "hex": len(re.findall(r"\\x[0-9a-fA-F]{2}", src)),
        "pool_refs": len(re.findall(r"\bA09\[\d{1,4}\]", src)),
    }


def s_inline(src: str, loc: dict) -> tuple[str, int]:
    from inline_safe2 import inline_positional

    pool_map = {}
    for k, v in (loc.get("pool") or {}).items():
        try:
            idx = int(k)
        except (TypeError, ValueError):
            continue
        if isinstance(v, str) and v and not v.isdigit():
            pool_map[idx] = v
    out, st = inline_positional(src, pool_map)
    return out, st["replaced"]


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    inp = Path(sys.argv[1])
    if not inp.exists():
        print("不存在:", inp)
        return 1
    outdir = ROOT / "re_out"
    outdir.mkdir(exist_ok=True)

    t0 = time.time()
    raw = inp.read_text(encoding="utf-8", errors="replace")
    print(f"源: {inp.name}  {len(raw):,} chars")
    rep = {"input": str(inp), "stages": []}

    def stage(name, src):
        ok, err = syntax_ok(src)
        m = metrics(src)
        rep["stages"].append({"name": name, **m, "syntax_ok": ok, "err": err})
        print(f"  {name:12} {m['chars']:>9,}  switch={m['switch']:<4} "
              f"state={m['state_loops']:<4} pool_refs={m['pool_refs']:<5} "
              f"syntax={'OK' if ok else 'FAIL'}")
        return ok

    stage("0_raw", raw)

    # --- 1 unescape
    from unescape_min import unescape_strings_only
    s1, ust = unescape_strings_only(raw)
    print(f"\n[1] unescape  字符串 {ust['strings']} 正则 {ust['regexes']} 改动 {ust['changed']}")
    if not stage("1_unescape", s1):
        print("  语法坏了，停在 unescape")
        (outdir / f"{inp.stem}.FAILED.js").write_text(s1, encoding="utf-8")
    (outdir / f"{inp.stem}.s1.js").write_text(s1, encoding="utf-8")

    # --- 2 inline
    from re_pipeline import locate
    loc = locate(s1)
    print(f"\n[2] locate/pool  {loc.get('pool_name')}  {len(loc.get('pool', {}))} 项")
    s2, n_inline = s_inline(s1, loc)
    print(f"    inline  {n_inline} 处")
    stage("2_inline", s2)
    (outdir / f"{inp.stem}.s2.js").write_text(s2, encoding="utf-8")

    # --- 3 deflatten
    from deflatten_v3 import flatten_all
    s3, blocks = flatten_all(s2)
    full = sum(1 for b in blocks if b["visited"] == b["cases"])
    print(f"\n[3] deflatten  {len(blocks)} 块（全解 {full}）")
    stage("3_deflatten", s3)
    (outdir / f"{inp.stem}.s3.js").write_text(s3, encoding="utf-8")

    # --- 4 antidebug
    from strip_antidebug import PRELUDE, find_predicate_usage, neuter
    picks = find_predicate_usage(s3)
    likely = [p for p in picks if p["pred"] != "expr"
              or any(k in (p["args"] or "") for k in ("typeof", "window", "Function"))]
    s4, n_neut = neuter(s3, likely)
    print(f"\n[4] antidebug  检测点 {len(likely)}  剥离 {n_neut}")
    stage("4_antidebug", s4)
    (outdir / f"{inp.stem}.s4.js").write_text(s4, encoding="utf-8")

    # runnable = prelude + s3（prelude 不能进 s4，因为 s4 已经把检测点改掉了）
    (outdir / f"{inp.stem}.runnable.js").write_text(PRELUDE + "\n" + s3,
                                                   encoding="utf-8")
    ok, _ = syntax_ok(PRELUDE + "\n" + s3)
    print(f"  runnable     syntax={'OK' if ok else 'FAIL'}")

    rep["elapsed_s"] = round(time.time() - t0, 1)
    (outdir / f"{inp.stem}.crack.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n耗时 {rep['elapsed_s']}s -> {outdir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
