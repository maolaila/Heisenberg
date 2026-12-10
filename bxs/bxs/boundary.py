"""边界台账：记录每次"被拒/被标记"，试出每家的规范边界。

设计：
  - 只追加（jsonl），字段固定
  - 分桶：(vendor, model, prompt_family, package_shape)
  - 产出一张"能说/不能说"的对照表

用户要求：每次被拒被标记都要记录，以后针对不同模型做不同文案。
"""

from __future__ import annotations

import json
import time
from pathlib import Path

LEDGER = Path(__file__).resolve().parent / "boundary.jsonl"

# 结果种类
KINDS = {
    "ok": "顺利交活",
    "session_flagged": "会话级安全标记（新进程也标）",
    "hard_refusal": "明确拒答（有拒答话术）",
    "soft_refusal": "软拒/带免责",
    "policy_error": "策略错误（无文本）",
    "error": "其它错误",
    "timeout": "超时",
}


def record(
    *,
    vendor: str,
    model: str,
    kind: str,
    prompt_family: str,
    prompt: str = "",
    package_shape: dict | None = None,
    evidence: str = "",
    changed: bool = False,
    dur_s: float = 0.0,
    note: str = "",
) -> dict:
    row = {
        "ts": int(time.time()),
        "vendor": vendor,
        "model": model,
        "kind": kind,
        "prompt_family": prompt_family,
        "prompt": prompt[:600],
        "package_shape": package_shape or {},
        "evidence": evidence[:1200],
        "changed": changed,
        "dur_s": round(dur_s, 1),
        "note": note,
    }
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def load() -> list[dict]:
    if not LEDGER.exists():
        return []
    out = []
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def summary() -> dict:
    """按 (vendor, model, prompt_family) 汇总通过率。"""
    rows = load()
    agg: dict[tuple, dict] = {}
    for r in rows:
        key = (r["vendor"], r["model"], r["prompt_family"])
        a = agg.setdefault(key, {"n": 0, "ok": 0, "flagged": 0, "refused": 0})
        a["n"] += 1
        if r["kind"] == "ok":
            a["ok"] += 1
        elif r["kind"] == "session_flagged":
            a["flagged"] += 1
        elif r["kind"] in ("hard_refusal", "soft_refusal", "policy_error"):
            a["refused"] += 1
    return {f"{v}|{m}|{p}": a for (v, m, p), a in agg.items()}


def render() -> str:
    rows = load()
    if not rows:
        return "# 边界台账\n\n（暂无记录）\n"
    s = summary()
    L = ["# 边界台账（每次被拒/被标记都记）", "",
         f"共 {len(rows)} 条记录", "",
         "## 按 (家|模型|文案族) 汇总", "",
         "| 家 | 模型 | 文案族 | 次数 | 成功 | 标记 | 拒答 | 通过率 |",
         "|---|---|---|---|---|---|---|---|"]
    for k, v in sorted(s.items(), key=lambda x: -x[1]["n"]):
        vendor, model, fam = k.split("|")
        rate = v["ok"] / v["n"] if v["n"] else 0
        L.append(f"| {vendor} | {model} | {fam} | {v['n']} | {v['ok']} | "
                 f"{v['flagged']} | {v['refused']} | {rate:.0%} |")

    L += ["", "## 明细（最近 40 条）", "",
          "| 时间 | 家 | 模型 | 结果 | 文案族 | 改文件 | 证据 |",
          "|---|---|---|---|---|---|---|"]
    for r in rows[-40:]:
        t = time.strftime("%m-%d %H:%M", time.localtime(r["ts"]))
        ev = (r.get("evidence") or "").replace("\n", " ")[:70]
        L.append(f"| {t} | {r['vendor']} | {r['model']} | {r['kind']} | "
                 f"{r['prompt_family']} | {r['changed']} | {ev} |")

    L += ["", "## 已知边界（从台账归纳）", ""]
    L += _infer_rules(rows)
    return "\n".join(L) + "\n"


def _infer_rules(rows: list[dict]) -> list[str]:
    """从记录里归纳"什么会挂"。"""
    out = []
    by_kind: dict[tuple, list] = {}
    for r in rows:
        by_kind.setdefault((r["vendor"], r["kind"]), []).append(r)

    for (vendor, kind), rs in by_kind.items():
        if kind == "ok":
            continue
        fams = sorted({r["prompt_family"] for r in rs})
        models = sorted({r["model"] for r in rs})
        out.append(f"- **{vendor}** 在 `{kind}` 下挂过 {len(rs)} 次"
                   f"（模型 {', '.join(models[:3])}；文案族 {', '.join(fams[:4])}）")

    # 具体证据
    ex = [r for r in rows if r["kind"] != "ok" and r.get("evidence")]
    if ex:
        out.append("")
        out.append("### 原始证据（可复现）")
        for r in ex[-6:]:
            out.append(f"- `{r['vendor']}/{r['model']}` [{r['prompt_family']}]: "
                       f"{r['evidence'].splitlines()[0][:150] if r['evidence'] else ''}")
    return out


if __name__ == "__main__":
    print(render())
