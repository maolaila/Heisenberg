"""T-11/T-12 收尾：完整流水线 —— 一条命令从原始 JS 到"源码级可读"。

用法：
    python crack.py <input.js> [-o outdir]

阶段：
  1 detect     识别保护类型（jscrambler / javascript-obfuscator / plain）
  2 unescape   还原 \\uXXXX / \\xXX
  3 locate     定位字符串池 + 拼接链
  4 decode     还原所有字符串
  5 verify     锚点验证（30 个可混淆锚点）
  6 deflatten  控制流展平（状态机 -> 顺序块）
  7 antidebug  反调试剥离（静态直通 + 运行时 prelude）
  8 inline     把 A09[n] 形式的引用替换成字面量
  9 report     输出报告

产物：
  <name>.stage1.js   解转义
  <name>.stage2.js   字符串已还原（A09[n] -> "xxx"）
  <name>.stage3.js   控制流已展平
  <name>.stage4.js   反调试已剥离（最终可读版）
  <name>.runnable.js 带 prelude 的可执行版
  <name>.report.json 全阶段指标
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def stage_detect(src: str) -> dict:
    from re_pipeline import detect

    return detect(src)


def stage_unescape(src: str) -> str:
    from re_pipeline import unescape

    return unescape(src)


def stage_locate(src: str) -> dict:
    from re_pipeline import locate

    return locate(src)


def stage_decode(loc: dict) -> dict:
    from re_pipeline import decode

    return decode(loc)


def stage_verify(dec: dict) -> dict:
    from re_pipeline import verify

    return verify(dec)


def stage_deflatten(src: str) -> tuple[str, dict]:
    """控制流展平（v3：支持 var S / S[n] 两种状态变量）。"""
    from deflatten_v3 import flatten_all

    out, blocks = flatten_all(src)
    full = sum(1 for b in blocks if b["visited"] == b["cases"])
    return out, {
        "blocks": len(blocks),
        "full_cover": full,
        "visited_ge2": sum(1 for b in blocks if b["visited"] >= 2),
    }


def stage_antidebug(src: str) -> tuple[str, dict]:
    from strip_antidebug import PRELUDE, find_predicate_usage, neuter

    picks = find_predicate_usage(src)
    likely = [p for p in picks if p["pred"] != "expr"
              or any(k in (p["args"] or "")
                     for k in ("typeof", "window", "Function"))]
    flat, n = neuter(src, likely)
    return PRELUDE + "\n" + flat, {
        "predicate_sites": len(picks),
        "likely": len(likely),
        "neutered": n,
        "remaining": len(find_predicate_usage(flat)),
    }


def stage_inline(src: str, loc: dict) -> tuple[str, int]:
    """把 A09[n] 替换成 "字面量"（只对已解码且有值、且非数字的索引）。"""
    pool_name = loc.get("pool_name") or ""
    pool = loc.get("pool") or {}
    if not pool_name or not pool:
        return src, 0

    # 先建完整字符串：把 A09[n] 的"链结果"也算进去
    # locate 已给出 pool 的最终值（build_pool_fixpoint 已展开链）
    mapping: dict[int, str] = {}
    for k, v in pool.items():
        try:
            idx = int(k)
        except (TypeError, ValueError):
            continue
        if isinstance(v, str) and v and not v.isdigit():
            mapping[idx] = v

    n = 0

    def repl(m: re.Match) -> str:
        nonlocal n
        idx = int(m.group(1))
        if idx in mapping:
            s = mapping[idx].replace("\\", "\\\\").replace('"', '\\"')
            n += 1
            return f'"{s}"'
        return m.group(0)

    out = re.sub(rf"\b{re.escape(pool_name)}\[(\d+)\]", repl, src)
    return out, n


def count_metrics(src: str) -> dict:
    return {
        "chars": len(src),
        "lines": src.count("\n") + 1,
        "switch": src.count("switch"),
        "case": len(re.findall(r"\bcase\s+\d+\s*:", src)),
        "state_loops": len(re.findall(
            r"for\s*\(\s*;\s*[A-Za-z_$][\w$]*\s*!==\s*\d+\s*;\s*\)", src)),
        "unic_esc": len(re.findall(r"\\u[0-9a-fA-F]{4}", src)),
        "hex_esc": len(re.findall(r"\\x[0-9a-fA-F]{2}", src)),
        "pool_refs": len(re.findall(r"\b[A-Za-z_$][\w$]*\[\d{1,4}\]", src)),
    }


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    inp = Path(sys.argv[1])
    outdir = Path(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[2] == "-o" \
        else ROOT / "re_out"
    outdir.mkdir(exist_ok=True)

    if not inp.exists():
        print("文件不存在:", inp)
        return 1

    t0 = time.time()
    raw = inp.read_text(encoding="utf-8", errors="replace")
    print(f"源: {inp.name}  {len(raw):,} chars")
    metrics = {"stage0_raw": count_metrics(raw)}

    # 1 detect
    d = stage_detect(raw)
    print(f"\n[1] detect   {d['kind']}")
    for k, v in d["features"].items():
        if v:
            print(f"      {k:20} {v}")

    # 2 unescape
    s1 = stage_unescape(raw)
    (outdir / f"{inp.stem}.stage1.js").write_text(s1, encoding="utf-8")
    metrics["stage1_unescape"] = count_metrics(s1)
    print(f"[2] unescape {len(raw):,} -> {len(s1):,}")

    # 3/4 locate + decode
    loc = stage_locate(s1)
    dec = stage_decode(loc)
    print(f"[3] locate   池={loc.get('pool_name')} "
          f"{len(loc.get('pool', {}))} 项 链={len(loc.get('chains', {}))}")
    print(f"[4] decode   {len(dec)} 个字符串")

    # 5 verify
    v = stage_verify(dec)
    print(f"[5] verify   {v['coverage']}  {'PASS' if v['ok'] else 'FAIL'}")

    # inline（在展平前做，因为展平会打散 A09 引用位置）
    s2, n_inline = stage_inline(s1, loc)
    (outdir / f"{inp.stem}.stage2.js").write_text(s2, encoding="utf-8")
    metrics["stage2_inline"] = count_metrics(s2)
    print(f"[6] inline   {n_inline} 处池引用 -> 字面量")

    # 6 deflatten
    s3, dstat = stage_deflatten(s2)
    (outdir / f"{inp.stem}.stage3.js").write_text(s3, encoding="utf-8")
    metrics["stage3_deflatten"] = count_metrics(s3)
    print(f"[7] deflat   {dstat['blocks']} 个状态机 -> 顺序块 "
          f"(全解 {dstat['full_cover']})")

    # 7 antidebug
    s4, ad = stage_antidebug(s3)
    (outdir / f"{inp.stem}.stage4.js").write_text(s4, encoding="utf-8")
    metrics["stage4_antidebug"] = count_metrics(s4)
    print(f"[8] antidebug 检测点 {ad['likely']} 处，剥离 {ad['neutered']}，"
          f"剩余 {ad['remaining']}")

    # runnable
    from strip_antidebug import PRELUDE
    (outdir / f"{inp.stem}.runnable.js").write_text(PRELUDE + "\n" + s3,
                                                   encoding="utf-8")

    # 9 report
    rep = {
        "input": str(inp),
        "kind": d["kind"],
        "features": {k: v for k, v in d["features"].items() if v},
        "pool_name": loc.get("pool_name"),
        "pool_size": len(loc.get("pool", {})),
        "strings_decoded": len(dec),
        "anchors": v["coverage"],
        "anchors_found": v["anchors_found"],
        "anchors_missing": v.get("anchors_missing", []),
        "inline_substitutions": n_inline,
        "deflatten": dstat,
        "antidebug": ad,
        "metrics": metrics,
        "elapsed_s": round(time.time() - t0, 1),
    }
    (outdir / f"{inp.stem}.report.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")

    print("\n" + "=" * 60)
    print(f"体积: {metrics['stage0_raw']['chars']:,} -> "
          f"{metrics['stage4_antidebug']['chars']:,}")
    print(f"switch: {metrics['stage0_raw']['switch']} -> "
          f"{metrics['stage4_antidebug']['switch']}")
    print(f"状态机: {metrics['stage0_raw']['state_loops']} -> "
          f"{metrics['stage4_antidebug']['state_loops']}")
    print(f"转义: {metrics['stage0_raw']['unic_esc'] + metrics['stage0_raw']['hex_esc']}"
          f" -> {metrics['stage4_antidebug']['unic_esc'] + metrics['stage4_antidebug']['hex_esc']}")
    print(f"耗时: {rep['elapsed_s']}s")
    print(f"\n-> {outdir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
