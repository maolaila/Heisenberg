"""修正形态判定：区分"Jscrambler 平坦化"和"业务 switch"。

业务 switch 的特征（Cocos 等）：
  - case 后多是 `return` / 简单赋值
  - 平均 case 间隔大（3000+ chars，说明是分散在业务逻辑里）
  - 没有 `for(;X!==N;)` / `while(X!==N)` 驱动
  - state 变量不被反复赋值成数字

Jscrambler 平坦化的特征：
  - 有 `for(;X!==N;)switch(X)` 或 `while(X!==N)switch(X)`
  - case 密集（间隔 50-600 chars）
  - case 体内有 `X=N` 的转移
  - 有 `X=N?A:B` 的条件转移
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

PLAIN_PROBES = [
    "getElementById", "addEventListener", "querySelector", "createElement",
    "requestAnimationFrame", "localStorage", "sessionStorage",
    "XMLHttpRequest", "JSON.stringify", "JSON.parse", "Math.floor",
    "Array.isArray", "Object.keys", "Object.assign", "String.fromCharCode",
    "prototype", "hasOwnProperty", "addListener", "dispatchEvent",
]

SV = r"(?:[A-Za-z_$][\w$]*(?:\[\d+\])?)"


def flat_score(src: str) -> dict:
    """算"真平坦化"得分。"""
    drv_for = len(re.findall(
        rf"for\s*\(\s*;\s*{SV}\s*!==\s*\d+\s*;\s*\)\s*\{{\s*switch", src))
    drv_while = len(re.findall(
        rf"while\s*\(\s*{SV}\s*!==\s*\d+\s*\)\s*\{{\s*switch", src))
    # 状态转移：X=N; 紧跟在 case 体内
    trans = len(re.findall(rf"\b{SV}\s*=\s*\d+\s*;\s*(?:break|}}\s*break)", src))
    cond_trans = len(re.findall(
        rf"\b{SV}\s*=\s*[^;]{{0,60}}\?\s*\d+\s*:\s*\d+\s*;", src))

    cases = [m.start() for m in re.finditer(r"\bcase\s+\d+\s*:", src)]
    avg_gap = 0
    if len(cases) > 20:
        seg = cases[:200]
        avg_gap = sum(seg[i + 1] - seg[i] for i in range(len(seg) - 1)) // (len(seg) - 1)

    # case 后是 return 的比例（业务 switch 特征）
    after = re.findall(r"case\s+\d+\s*:\s*(.{0,10})", src)
    ret_ratio = (sum(1 for a in after if a.strip().startswith("return")) /
                 max(1, len(after)))

    drivers = drv_for + drv_while
    # 真平坦化：有驱动 + 有转移 + case 间隔小
    is_flat = (drivers >= 3 and (trans + cond_trans) >= 20) or \
              (drivers >= 10 and avg_gap and avg_gap < 1200)

    return {
        "drivers": drivers,
        "trans": trans,
        "cond_trans": cond_trans,
        "cases": len(cases),
        "avg_case_gap": avg_gap,
        "return_ratio": round(ret_ratio, 2),
        "is_flat": is_flat,
    }


def analyze(src: str) -> dict:
    plain_hits = [p for p in PLAIN_PROBES if p in src]
    plain = len(plain_hits) >= 6
    f = flat_score(src)

    pool_decl = len(re.findall(r"=\s*\[arguments\]", src))
    pool_add = len(re.findall(
        r"([A-Za-z_$][\w$]{0,14})\[(\d+)\]\s*\+=\s*\1\[(\d+)\]", src))
    has_pool = pool_decl > 0 or pool_add > 20

    u = len(re.findall(r"\\u[0-9a-fA-F]{4}", src))
    x = len(re.findall(r"\\x[0-9a-fA-F]{2}", src))

    if has_pool and f["is_flat"]:
        shape = "S2_pool_flat"          # 池 + 平坦化（最重）
    elif has_pool:
        shape = "S2_pool_only"
    elif f["is_flat"] and not plain:
        shape = "S3_flat_obfstring"     # 平坦化但字符串藏了（少见）
    elif f["is_flat"] and plain:
        shape = "S1_flat_plain"         # 平坦化 + 明文（轻）
    else:
        shape = "S0_plain"              # 未混淆

    return {
        "shape": shape,
        "plain_probes": len(plain_hits),
        "esc_u": u,
        "esc_x": x,
        "pool_decl": pool_decl,
        "pool_add": pool_add,
        "flat": f,
        "needs": {
            "unescape": (u + x) > 20,
            "locate": has_pool,
            "deflatten": f["is_flat"],
        },
    }


def main() -> int:
    ROOT = Path(r"C:\Heisenberg\jili采集")
    files = sorted(p for p in ROOT.rglob("*.js")
                   if "node_modules" not in str(p)
                   and p.stat().st_size > 50000
                   and not p.name.endswith((".s1safe.js", ".s1str.js")))
    print(f"{'文件':42} {'大小':>10} {'形态':20} 明文 drv trans gap  ret 需要")
    print("-" * 122)
    out = []
    for p in files:
        src = p.read_text(encoding="utf-8", errors="replace")
        a = analyze(src)
        f = a["flat"]
        need = "+".join(k for k, v in a["needs"].items() if v) or "none"
        rel = str(p.relative_to(ROOT))
        print(f"{rel[:42]:42} {p.stat().st_size:>10,} {a['shape']:20} "
              f"{a['plain_probes']:>4} {f['drivers']:>3} {f['trans']:>5} "
              f"{f['avg_case_gap']:>5} {f['return_ratio']:>4} {need}")
        out.append({"file": rel, **a})

    (Path(__file__).resolve().parent / "shape_report.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    from collections import Counter
    print("\n形态分布:", dict(Counter(o["shape"] for o in out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
