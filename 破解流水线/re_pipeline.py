"""RE 通用破解流水线：从任意 JS 包到"可读代码"。

五步，每步产出可验证：
  1. detect   识别保护类型（Jscrambler / javascript-obfuscator / 无）
  2. locate   找到字符串池和拼接链
  3. decode   还原字符串（可验证：还原数 > 0）
  4. verify   用"已知明文"回放（如 API 名单必须出现）
  5. report   产出报告

用法: python re_pipeline.py <js文件> [--out 目录]
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

# 已知明文锚点（用来验证还原正确）
KNOWN_ANCHORS = [
    "window", "Proxy", "WeakMap", "WeakSet", "JSON", "Error", "NaN",
    "isFinite", "parseInt", "setTimeout", "atob", "decodeURIComponent",
    "performance", "Float32Array", "Uint8ClampedArray", "execArgv",
    "undefined", "function", "return", "prototype", "constructor",
    "Math", "Array", "Object", "String", "Number", "Boolean",
]


def detect(src: str) -> dict:
    """识别混淆类型。"""
    feats = {
        "switch_case": len(re.findall(r"\bswitch\s*\(", src)),
        "case_labels": len(re.findall(r"\bcase\s+\d+\s*:", src)),
        "unicode_esc": len(re.findall(r"\\u[0-9a-fA-F]{4}", src)),
        "hex_esc": len(re.findall(r"\\x[0-9a-fA-F]{2}", src)),
        "fromCharCode": src.count("fromCharCode"),
        "atob": len(re.findall(r"\batob\b", src)),
        "string_array": len(re.findall(r"\[(?:\s*'[^']*'\s*,){20,}", src)),
        "underscore_RF": src.count("_RF.push"),
        "system_register": src.count("System.register"),
        "jscrambler_marker": int("SendJscramblerLog" in src),
    }
    kind = "unknown"
    if feats["case_labels"] > 100 and feats["switch_case"] > 50:
        kind = "jscrambler"
    elif feats["string_array"] > 3:
        kind = "javascript-obfuscator"
    elif feats["system_register"] > 0 and feats["case_labels"] < 10:
        kind = "cocos-bundle (light)"
    elif feats["case_labels"] == 0 and feats["switch_case"] == 0:
        kind = "plain"
    return {"kind": kind, "features": feats}


def unescape(src: str) -> str:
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

    return re.sub(r"\\x([0-9a-fA-F]{2})", x, re.sub(r"\\u([0-9a-fA-F]{4})", u, src))


_SKIP = {"top", "bottom", "left", "right", "length", "apply", "call", "bind"}


def locate(src: str) -> dict:
    """字符串池 + 拼接链（v2：支持 Jscrambler 真实结构）。

    实测结构：
        var NAME=[arguments];
        NAME[n]="lit";            <- 种子（双/单引号均可）
        NAME[dst] += NAME[src];   <- 拼接链
        NAME[dst] = NAME[src];    <- 链起点
    """
    from locate_v2 import pick_pool, parse_assignments, build_pool_fixpoint, decode_usage

    pool_name = pick_pool(src)
    if not pool_name:
        return {"pool_name": "", "pool": {}, "chains": {}, "usages": {}}

    assigns = parse_assignments(src, pool_name)
    pool = build_pool_fixpoint(src, pool_name)
    usages = decode_usage(src, pool_name, pool)

    # 兼容旧接口：把赋值链还原成 {dst: [src...]} 形式
    chains: dict[int, list[int]] = {}
    for op, kind, dest, payload in assigns:
        if kind == "ref":
            chains.setdefault(dest, []).append(payload)

    return {"pool_name": pool_name, "pool": pool, "chains": chains,
            "usages": usages, "assignments": len(assigns)}


def decode(loc: dict) -> dict:
    """返回所有还原出的字符串（池条目 + 使用点）。"""
    out = {}
    for k, v in (loc.get("pool") or {}).items():
        if v:
            out[f"pool[{k}]"] = v
    for k, v in (loc.get("usages") or {}).items():
        if v:
            out[f"use[{k}]"] = v
    return out


# 会被字符串池混淆的锚点（这些是真正的验收标准）
MANGLEABLE_ANCHORS = [
    "window", "Proxy", "WeakMap", "WeakSet", "JSON", "Error",
    "parseInt", "setTimeout", "atob", "decodeURIComponent",
    "performance", "Float32Array", "Uint8ClampedArray", "execArgv",
    "undefined", "Math", "Array", "Object", "String", "Number", "Boolean",
    "Reflect", "XMLHttpRequest", "navigator", "process", "Map", "Date",
    "RegExp", "Function", "isFinite",
]

# 语法关键字：不会被混淆，仅作参考
SYNTAX_ANCHORS = ["function", "return", "prototype", "constructor", "NaN"]


def deflatten(src: str) -> tuple[str, int]:
    """控制流展平还原。返回 (新源码, 解掉的块数)。"""
    from deflatten import flatten_all

    out, blocks = flatten_all(src)
    return out, len(blocks)


def verify(decoded: dict) -> dict:
    vals = list(decoded.values())
    found = [a for a in MANGLEABLE_ANCHORS if any(a in v for v in vals)]
    missing = [a for a in MANGLEABLE_ANCHORS if a not in found]
    cov = len(found) / len(MANGLEABLE_ANCHORS) if MANGLEABLE_ANCHORS else 0
    return {
        "anchors_found": found,
        "anchors_missing": missing,
        "coverage": f"{len(found)}/{len(MANGLEABLE_ANCHORS)}",
        "pct": round(cov * 100, 1),
        "ok": cov >= 0.9,
        "note": "NaN/function/return/prototype/constructor 是语法词，不在池里",
    }


def main() -> int:
    if len(sys.argv) < 2:
        print("用法: python re_pipeline.py <js文件>")
        return 2
    p = Path(sys.argv[1])
    if not p.exists():
        print("文件不存在:", p)
        return 2
    src = p.read_text(encoding="utf-8", errors="replace")
    print(f"源: {p.name}  {len(src):,} chars\n")

    print("== 1. 识别")
    d = detect(src)
    print(f"   类型: {d['kind']}")
    for k, v in d["features"].items():
        if v:
            print(f"     {k:20} {v}")

    print("\n== 2. 定位")
    loc = locate(unescape(src))
    print(f"   池: {loc['pool_name']}  {len(loc['pool'])} 项")
    print(f"   链: {len(loc['chains'])} 条")

    print("\n== 3. 解码")
    dec = decode(loc)
    print(f"   还原: {len(dec)} 个字符串")
    for k in sorted(dec)[:12]:
        print(f"     [{k}] {dec[k]!r}")

    print("\n== 4. 验证")
    v = verify(dec)
    print(f"   锚点命中: {v['anchors_found']}")
    print(f"   覆盖率: {v['coverage']}  {'PASS' if v['ok'] else 'FAIL'}")

    out = Path("re_out")
    out.mkdir(exist_ok=True)
    (out / f"{p.stem}_strings.json").write_text(
        json.dumps(dec, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / f"{p.stem}_report.json").write_text(json.dumps(
        {"detect": d, "locate": {"pool": len(loc["pool"]), "chains": len(loc["chains"]), "deflatten": loc.get("deflatten")},
         "decoded": len(dec), "verify": v}, ensure_ascii=False, indent=1), encoding="utf-8")
    # ---- 5. 控制流展平 ----
    if d["kind"] == "jscrambler":
        print("\n== 5. 控制流展平")
        flat, nblk = deflatten(src)
        n_before = len(re.findall(r"for\s*\(\s*;\s*[A-Za-z_$][\w$]*\s*!==\s*\d+\s*;\s*\)",
                                 src))
        n_after = len(re.findall(r"for\s*\(\s*;\s*[A-Za-z_$][\w$]*\s*!==\s*\d+\s*;\s*\)",
                                flat))
        print(f"   状态机: {n_before} -> {n_after}   解掉 {nblk} 个块")
        print(f"   体积: {len(src):,} -> {len(flat):,} chars")
        (out / f"{p.stem}.deflat.js").write_text(flat, encoding="utf-8")
        loc["deflatten"] = {"blocks": nblk, "before": n_before, "after": n_after}

    print(f"\n   -> re_out/")
    return 0 if v["ok"] or d["kind"] == "plain" else 1


if __name__ == "__main__":
    sys.exit(main())
