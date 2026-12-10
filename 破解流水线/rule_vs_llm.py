"""规则 vs LLM 覆盖率对比：决定 LLM 只补哪些。

目标：
  1. 规则能命名多少（按作用域去重）
  2. 规则漏掉多少
  3. 漏掉的那批，值不值得 LLM 跑
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import semantic_rename2 as sr2

SRC = Path(r"D:\work-jobs\bxs\code\破解流水线\re_out\index.2676d.s3.js")
src = SRC.read_text(encoding="utf-8", errors="replace")
clean = sr2.make_clean(src)
slices = sr2.find_slices(src, clean)
print(f"切片 {len(slices)}  变量总数 {sum(len(s.names) for s in slices)}")

# 规则（复用 semantic_rename 的 RULES）
RULES = [
    (r"\bfor\s*\(\s*(?:var\s+)?{n}\s*=\s*0\s*;", "idx"),
    (r"=\s*{n}\.length\s*;", "len"),
    (r"\b{n}\.prototype\b", "Cls"),
    (r"new\s+{n}\s*\(", "Cls"),
    (r"\b{n}\.(?:call|apply|bind)\s*\(", "fn"),
    (r"\b{n}\.push\s*\(", "list"),
    (r"\b{n}\.join\s*\(", "list"),
    (r"\b{n}\s*\+=\s*[\"']", "str"),
    (r"\b{n}\.length\b", "arr"),
    (r"\b{n}\[", "arr"),
    (r"\b{n}\s*\(", "fn"),
    (r"\b{n}\s*\+=", "acc"),
    (r"\b{n}\.[A-Za-z_$][\w$]*\s*[=(]", "obj"),
    (r"typeof\s+{n}\b", "val"),
    (r"\b{n}\s*=\s*[\"']", "str"),
    (r"\b{n}\s*=\s*new\s+", "inst"),
    (r"\+\+\s*{n}\b|\b{n}\+\+", "num"),
    (r"if\s*\(\s*{n}\b", "cond"),
]


def rule_name(text: str, nm: str) -> str:
    e = re.escape(nm)
    for pat, label in RULES:
        if re.search(pat.replace("{n}", e), text):
            return label
    return ""


hit = Counter()
miss = Counter()
named_total = 0
miss_total = 0
miss_by_count = Counter()

for sl in slices:
    for nm in sl.names:
        r = rule_name(sl.text, nm)
        if r:
            hit[r] += 1
            named_total += 1
        else:
            miss_total += 1
            # 记录漏掉的变量名（统计出现频率）
            miss[nm] += 1

total = named_total + miss_total
print(f"\n=== 规则覆盖 ===")
print(f"  能命名 {named_total}/{total} = {named_total/max(1,total):.1%}")
print(f"  漏掉   {miss_total}/{total} = {miss_total/max(1,total):.1%}")
print(f"\n  命名分布: {dict(hit.most_common())}")

# 漏掉的变量里，出现最多的前 20
print(f"\n=== 漏掉的高频变量（前 20）")
for nm, c in miss.most_common(20):
    print(f"  {nm:10} {c} 次")

# 漏掉的变量集中在多少个切片里？
miss_slices = [sl for sl in slices if any(not rule_name(sl.text, n) for n in sl.names)]
print(f"\n=== 需要 LLM 的切片: {len(miss_slices)}/{len(slices)} "
      f"({len(miss_slices)/max(1,len(slices)):.0%})")

# 按批大小 4/800 分组，估算耗时
groups = sr2.batch_slices(miss_slices, max_chars=800, max_slices=4)
print(f"  按 4片/800字符 打包 -> {len(groups)} 批")
print(f"  按 2.11 变量/s 估算 -> 需要处理 "
      f"{sum(sum(len(s.names) for s in g) for g in groups)} 变量的批次")

# 只有 1-2 个漏变量的切片，值不值得 LLM？
small = sum(1 for sl in miss_slices if sum(1 for n in sl.names if not rule_name(sl.text, n)) <= 2)
print(f"\n  其中「只漏 1-2 个变量」的切片: {small}/{len(miss_slices)} "
      f"({small/max(1,len(miss_slices)):.0%})")

(HERE / "re_out" / "rule_vs_llm.json").write_text(json.dumps({
    "slices": len(slices),
    "vars_total": total,
    "rule_named": named_total,
    "rule_coverage": round(named_total / max(1, total), 4),
    "miss_total": miss_total,
    "miss_slices": len(miss_slices),
    "miss_groups_4_800": len(groups),
    "small_miss_slices": small,
    "named_dist": dict(hit),
    "top_miss": miss.most_common(30),
}, ensure_ascii=False, indent=1), encoding="utf-8")
print("\n-> re_out/rule_vs_llm.json")
