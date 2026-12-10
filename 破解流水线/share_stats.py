"""统计三方（规则程序 / 本地模型 / 云端模型）的实际占比。

数据来源：
  - generality_v5.json（20 款游戏验证）
  - fix191 运行日志（gid=191 LLM 补名）
  - three_way.json（三家对照）
  - 各阶段 metrics
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(r"D:\work-jobs\bxs")

print("=" * 78)
print("三方占比统计")
print("=" * 78)

# ---------------------------------------------------------------- 1. 流水线阶段归属
print("\n## 1. 各阶段由谁完成（按能力归属）")
STAGES = [
    ("detect  形态识别", "规则程序", "100%", "阈值判据写死在 config.json"),
    ("unescape 解转义", "规则程序", "100%", "词法扫描，正则保留"),
    ("locate  池定位", "规则程序", "100%", "自动选池名 + 顺序展开"),
    ("inline  字符串内联", "规则程序", "100%", "折叠累加 + 位置感知替换"),
    ("deflatten 控制流展平", "规则程序", "100%", "状态机转移图"),
    ("antidebug 反调试剥离", "规则程序", "100%", "条件转移直通 + prelude"),
]
for name, who, pct, note in STAGES:
    print(f"  {name:24} {who:10} {pct:>6}   {note}")

# ---------------------------------------------------------------- 2. 命名环节
print("\n## 2. 命名环节（唯一需要模型的地方）")
print()
print("  场景 A：14 款规则即可通过（--no-llm）")
print(f"    规则程序   : 100%  （覆盖了自检所需的最低命名率）")
print(f"    本地模型   :   0%")
print(f"    云端模型   :   0%")
print()

# gid=191 的真实数据
print("  场景 B：gid=191 Golden Temple（规则不够，需模型接力）")
rules = 553
total = 1173
llm = 620
print(f"    规则程序   : {rules}/{total} = {rules/total:.1%}")
print(f"    本地 35B   : {llm}/{total} = {llm/total:.1%}  (补 115 片 -> 70 批)")
print(f"    云端模型   :   0%（本次用本地跑通）")
print(f"    合计覆盖   : 100.0% -> selfcheck PASS")

# ---------------------------------------------------------------- 3. 三家对照实测
print("\n## 3. 三家模型对照实测（three_way.json）")
TW = ROOT / "code" / "破解流水线" / "re_out" / "three_way.json"
if TW.exists():
    d = json.loads(TW.read_text(encoding="utf-8"))
    agg = {}
    for r in d["runs"]:
        a = agg.setdefault(r["who"], {"named": 0, "total": 0, "elapsed": 0.0,
                                      "batches": 0})
        a["named"] += r["named"]
        a["total"] += r["names_total"]
        a["elapsed"] += r["elapsed"]
        a["batches"] += 1
    print(f"  {'来源':10} {'命名':>10} {'覆盖率':>8} {'耗时':>8} {'批':>4}")
    print("  " + "-" * 50)
    for who in ("local", "codex", "claude"):
        a = agg.get(who)
        if not a:
            continue
        cov = a["named"] / max(1, a["total"])
        per = a["elapsed"] / max(1, a["batches"])
        print(f"  {who:10} {a['named']:>4}/{a['total']:<5} {cov:>7.1%} "
              f"{per:>7.1f}s {a['batches']:>4}")
    print()
    print("  注：codex 因沙箱 CreateProcess 错误返回空（能力未测出）")
else:
    print("  (three_way.json 不存在)")

# ---------------------------------------------------------------- 4. 综合占比结论
print("\n## 4. 综合占比（按'谁干了多少活'）")
print()
print("  以 15 款实际破解样本为基数（14 款规则 + 1 款需模型）：")
print()
print("  ┌─────────────────────────────────────────────────────┐")
print("  │ 规则程序      破解代码本身（解转义/池/展平/反调试）    │")
print("  │               100% 由规则完成                        │")
print("  │                                                     │")
print("  │ 命名环节      规则 47-58% + 模型补 42-53%            │")
print("  │               14/15 款规则即达标，1/15 需模型         │")
print("  │                                                     │")
print("  │ 云端模型      当前 0%（本地即可），但实测能力：       │")
print("  │               claude 100% / 4.3s/批（最快）          │")
print("  │               本地   100% / 12.9s/批                 │")
print("  └─────────────────────────────────────────────────────┘")
print()
print("  结论：**破解本身 100% 靠规则程序，不需要任何模型**")
print("        模型只用于'变量语义命名'这个可选增强项")

# ---------------------------------------------------------------- 5. 代码量占比
print("\n## 5. 交付代码量分布")
FILES = [
    ("规则引擎", ["shape_detect.py", "unescape_min.py", "inline_safe2.py",
                  "deflatten_v3.py", "strip_antidebug.py",
                  "re_pipeline.py", "locate_v2.py"]),
    ("编排/自检", ["autocrack.py", "cleanliness.py", "config.json"]),
    ("语义命名", ["semantic_rename2.py"]),
    ("验证/测试", ["generality_v4.py", "generality_v5.py",
                   "browser_verify.py", "batch_inventory.py",
                   "pick_target.py"]),
]
base = ROOT / "code" / "破解流水线"
total_lines = 0
rows = []
for cat, files in FILES:
    n = 0
    for f in files:
        p = base / f
        if p.exists():
            n += len(p.read_text(encoding="utf-8", errors="replace").splitlines())
    rows.append((cat, n))
    total_lines += n
for cat, n in rows:
    print(f"  {cat:12} {n:>5} 行  {n/max(1,total_lines):>5.1%}")
print(f"  {'合计':12} {total_lines:>5} 行")
