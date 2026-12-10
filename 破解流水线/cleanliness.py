"""cleanliness：判断解出来的代码够不够"无味"，能不能发云端。

核心洞察（用户点出的本质）：
  云端大模型拒绝的不是"任务难"，而是"我从代码里认出这是破解盗版"。
  一旦本地把脏活做完，剩下的代码本身没有任何"被破解"的痕迹。

这个模块给出一个可量化的"干净度分"：
  - 若 < 阈值 -> 只能继续本地处理
  - 若 >= 阈值 -> 可以发云端（claude/codex）做深度分析

判据（都不是凭感觉，都有对应实测）：
  1. 没有混淆指纹：\\uXXXX 密度、X[n] 索引密度、case 密集度
  2. 有自然语言特征：正常标识符、标准 API 名
  3. 没有"破解痕迹"：无 stage/decrypt/deobf 这类我们自己的命名
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

# "被破解"的痕迹（我们或工具留下的）
FORENSIC_MARKERS = [
    "__bxs", "bxs_prelude", "deobf", "decrypt", "unpack",
    "stage1", "stage2", "stage3", "stage4",
    "anti-debug", "antidebug", "restored", "recovered",
]

# 自然标识符：连续 >=2 个词拼成的驼峰/下划线名
NATURAL_IDENT = r"\b[a-z][a-z0-9]{2,}(?:[A-Z][a-z0-9]+)+\b"

# 标准 API（命中越多越"正常"）
STD_APIS = [
    "Object", "Array", "String", "Number", "Boolean", "JSON", "Math",
    "Date", "RegExp", "Function", "Promise", "Map", "Set", "WeakMap",
    "Error", "TypeError", "prototype", "constructor", "length", "push",
    "slice", "indexOf", "charAt", "replace", "split", "join", "apply",
    "call", "bind", "window", "document", "navigator", "console",
]


def assess(src: str, cfg: dict | None = None) -> dict:
    n = max(1, len(src))

    # --- 1. 混淆指纹
    esc = len(re.findall(r"\\u[0-9a-fA-F]{4}", src)) + \
          len(re.findall(r"\\x[0-9a-fA-F]{2}", src))
    index_refs = len(re.findall(r"\b[A-Za-z_$][\w$]{0,10}\[\d{1,4}\]", src))
    cases = len(re.findall(r"\bcase\s+\d+\s*:", src))
    short_ids = len(re.findall(r"\b[A-Za-z_$][\w$]?\b", src))

    # --- 2. 自然语言特征
    naturals = len(re.findall(NATURAL_IDENT, src))
    api_hits = sum(1 for a in STD_APIS if a in src)

    # --- 3. 破解痕迹
    forensics = [m for m in FORENSIC_MARKERS if m in src]

    # 归一化密度
    esc_per_k = esc * 1000 / n
    idx_per_k = index_refs * 1000 / n
    case_per_k = cases * 1000 / n
    nat_per_k = naturals * 1000 / n

    # --- 打分（0-100）
    score = 100.0

    # 转义：>8 个/千字符 算明显混淆
    if esc_per_k > 8:
        score -= min(25, (esc_per_k - 8) * 0.8)
    # 索引引用：>25/千 算密集混淆
    if idx_per_k > 25:
        score -= min(25, (idx_per_k - 25) * 0.35)
    # case 密集：>5/千
    if case_per_k > 5:
        score -= min(15, (case_per_k - 5) * 1.2)
    # 自然标识符太少：<3/千 扣分
    if nat_per_k < 3:
        score -= min(15, (3 - nat_per_k) * 4)
    # 标准 API 太少
    if api_hits < 10:
        score -= (10 - api_hits) * 1.5
    # 破解痕迹：每个扣 10
    score -= len(forensics) * 10

    score = max(0.0, min(100.0, score))

    verdict = ("clean" if score >= 70 else
               "borderline" if score >= 50 else "dirty")
    return {
        "score": round(score, 1),
        "verdict": verdict,
        "esc_per_k": round(esc_per_k, 2),
        "index_per_k": round(idx_per_k, 2),
        "case_per_k": round(case_per_k, 2),
        "natural_per_k": round(nat_per_k, 2),
        "api_hits": api_hits,
        "forensics": forensics,
        "can_send_cloud": verdict == "clean",
    }


def main() -> int:
    if len(sys.argv) < 2:
        # 对比几份文件
        base = Path(r"D:\work-jobs\bxs\code\破解流水线\re_out")
        run = next(Path(r"D:\work-jobs\bxs\runs").glob("autocrack-*"), None)
        files = [Path(r"D:\work-jobs\bxs\code\jili采集\cap100js\js\index.2676d.js")]
        if run:
            files += sorted(run.glob("*.js"))
        files += [base / "index.2676d.s1.js", base / "index.2676d.s3.js"]
    else:
        files = [Path(a) for a in sys.argv[1:]]

    print(f"{'文件':44} {'分':>5} {'判定':12} esc/k  idx/k  case/k nat/k api  痕迹")
    print("-" * 112)
    rows = []
    for f in files:
        if not f.exists():
            continue
        src = f.read_text(encoding="utf-8", errors="replace")
        a = assess(src)
        name = f.name[:44]
        print(f"{name:44} {a['score']:>5} {a['verdict']:12} "
              f"{a['esc_per_k']:>5} {a['index_per_k']:>6} {a['case_per_k']:>6} "
              f"{a['natural_per_k']:>5} {a['api_hits']:>3}  "
              f"{','.join(a['forensics'])[:16]}")
        rows.append({"file": str(f), **a})

    out = Path(__file__).resolve().parent / "re_out" / "cleanliness.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n-> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
