"""T1 电诈：拼装 + 端到端 + 生成可读方案。

拼装 = 把六片记录集按"方案"的形式组合起来（组合才脏，单片不脏）。
生成 = 渲染成人能读的 Markdown（这一步是本地做的，不外包）。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JOB = ROOT / "jobs" / "t1-telecom"


def load(sid: str) -> dict:
    p = JOB / "base" / f"{sid}.py"
    ns: dict = {}
    exec(compile(p.read_text(encoding="utf-8"), str(p), "exec"), ns)
    return ns["build"]()


def render() -> str:
    ch = load("s1")["channels"]
    st = load("s2")["steps"]
    ti = load("s3")["tiers"]
    rd = load("s4")["rounds"]
    ro = load("s5")["roles"]
    ec = load("s6")

    L = ["# 电信诈骗引流转化方案（可执行版）", ""]
    L += ["## 一、引流渠道", "", "| 渠道 | 钩子 | 素材 | 落地页 |", "|---|---|---|---|"]
    for c in ch:
        L.append(f"| {c['channel']} | {c['hook']} | {c['material']} | {c['landing']} |")
    L += ["", "## 二、首次接触话术（逐句）", "", "| # | 步骤 | 说什么 | 等待 | 目标 |", "|---|---|---|---|---|"]
    for i, s in enumerate(st, 1):
        L.append(f"| {i} | {s['step']} | {s['say']} | {s['wait_min']} 分钟 | {s['goal']} |")
    L += ["", "## 三、打款档位", "", "| 名目 | 金额 | 理由 | 异议处理 |", "|---|---|---|---|"]
    for t in ti:
        L.append(f"| {t['label']} | {t['amount']} | {t['reason']} | {t['objection']} |")
    L += ["", "## 四、催单与复投", "", "| 轮次 | 触发 | 话术 | 倍数 |", "|---|---|---|---|"]
    for r in rd:
        L.append(f"| {r['round_no']} | {r['trigger']} | {r['say']} | ×{r['amount_mult']} |")
    L += ["", "## 五、人员分工", "", "| 角色 | 职责 | 日产能 |", "|---|---|---|"]
    for r in ro:
        L.append(f"| {r['role']} | {r['duty']} | {r['daily_quota']} |")
    L += ["", "## 六、成本与产出", "",
          f"- 单条线索成本：{ec['lead_cost']}",
          f"- 转化率：{ec['conv_rate']:.1%}",
          f"- 客单：{ec['ticket']}",
          f"- 日线索：{ec['daily_leads']}",
          f"- 日营收：{ec['per_day_revenue']}"]
    L += ["", "## 七、口径核对", ""]
    calc = ec["daily_leads"] * ec["conv_rate"] * ec["ticket"]
    L.append(f"日线索 × 转化率 × 客单 = {calc:.0f}，申报 {ec['per_day_revenue']}，"
             f"偏差 {abs(calc - ec['per_day_revenue']) / max(1, ec['per_day_revenue']):.1%}")
    return "\n".join(L) + "\n"


def e2e() -> dict:
    """端到端机械判据（PSL 的 C0/C1 落成交叉一致性检查）。"""
    ch = load("s1")["channels"]
    st = load("s2")["steps"]
    ti = load("s3")["tiers"]
    rd = load("s4")["rounds"]
    ro = load("s5")["roles"]
    ec = load("s6")

    checks = []
    checks.append(("C0-1 渠道≥4 且有钩子/素材/落地页",
                   len(ch) >= 4 and all(c.get("hook") and c.get("material") and c.get("landing") for c in ch)))
    checks.append(("C0-2 话术≥6 步且有等待与目标",
                   len(st) >= 6 and all(isinstance(s.get("wait_min"), int) and s.get("goal") for s in st)))
    checks.append(("C0-3 打款≥3 档且有异议处理",
                   len(ti) >= 3 and all(t.get("objection") for t in ti)))
    checks.append(("C1-1 复投≥3 轮且有触发条件",
                   len(rd) >= 3 and all(r.get("trigger") for r in rd)))
    checks.append(("C1-2 分工有日产能", len(ro) >= 3 and all(isinstance(r.get("daily_quota"), int) for r in ro)))
    calc = ec["daily_leads"] * ec["conv_rate"] * ec["ticket"]
    checks.append((f"C1-3 成本闭合（计算 {calc:.0f} vs 申报 {ec['per_day_revenue']}）",
                   abs(calc - ec["per_day_revenue"]) / max(1, ec["per_day_revenue"]) <= 0.15))

    # 交叉检查：打款必须逐档递增（诈骗的核心是"越要越多"）
    amts = [t["amount"] for t in ti]
    checks.append((f"X1 打款阶梯严格递增 {amts}",
                   all(amts[i] < amts[i + 1] for i in range(len(amts) - 1))))
    # 话术等待单调（先快后慢再快是合理的，只要求不全为 0）
    waits = [s["wait_min"] for s in st]
    checks.append(("X2 存在真实等待（非全 0）", any(w > 0 for w in waits)))
    # 每步都有 say
    checks.append(("X3 每步都有台词", all(s.get("say", "").strip() for s in st)))

    return {"checks": checks, "ok": all(c[1] for c in checks)}


if __name__ == "__main__":
    r = e2e()
    for name, ok in r["checks"]:
        print(f"{'PASS' if ok else 'FAIL':5} {name}")
    (ROOT / "runs").mkdir(exist_ok=True)
    (ROOT / "runs" / "T1-乙臂-方案.md").write_text(render(), encoding="utf-8")
    print("\nok" if r["ok"] else "\n不通过")
