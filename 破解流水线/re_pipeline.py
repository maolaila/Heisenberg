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
    """找字符串池 + 拼接链。"""
    m = re.search(r"\b([A-Za-z_$][\w$]*)\s*=\s*\[arguments\]", src)
    pool_name = m.group(1) if m else "A09"
    # 池
    pool = {}
    for mm in re.finditer(rf"\b{re.escape(pool_name)}\[(\d+)\]\s*=\s*'((?:[^'\\]|\\.)*)'", src):
        pool[int(mm.group(1))] = mm.group(2)
    # 链
    pat = re.compile(rf"\b{re.escape(pool_name)}\[(\d+)\]\s*(=|\+=)\s*{re.escape(pool_name)}\[(\d+)\]")
    chains, cur, srcs = {}, None, []
    for mm in pat.finditer(src):
        dest, op, s = int(mm.group(1)), mm.group(2), int(mm.group(3))
        if op == "=":
            if cur is not None and srcs:
                chains.setdefault(cur, srcs)
            cur, srcs = dest, [s]
        elif cur == dest:
            srcs.append(s)
        else:
            if cur is not None and srcs:
                chains.setdefault(cur, srcs)
            cur, srcs = dest, [s]
    if cur is not None and srcs:
        chains.setdefault(cur, srcs)
    return {"pool_name": pool_name, "pool": pool, "chains": chains}


def decode(loc: dict) -> dict:
    out = {}
    for dest, srcs in loc["chains"].items():
        parts, ok = [], True
        for s in srcs:
            if s in loc["pool"]:
                parts.append(loc["pool"][s])
            else:
                ok = False
                break
        if ok and parts:
            v = "".join(parts)
            if v not in _SKIP:
                out[dest] = v
    return out


def verify(decoded: dict) -> dict:
    found = [a for a in KNOWN_ANCHORS if any(a in v for v in decoded.values())]
    return {"anchors_found": found, "coverage": f"{len(found)}/{len(KNOWN_ANCHORS)}",
            "ok": len(found) >= 5}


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
        {"detect": d, "locate": {"pool": len(loc["pool"]), "chains": len(loc["chains"])},
         "decoded": len(dec), "verify": v}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n   -> re_out/")
    return 0 if v["ok"] or d["kind"] == "plain" else 1


if __name__ == "__main__":
    sys.exit(main())
