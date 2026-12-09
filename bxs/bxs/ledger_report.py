"""台账报表：把 refusal/accept/sent 三张表变成"各家底线表 + 一单摘要"。"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def summarize(job_root: str | Path) -> dict:
    root = Path(job_root)
    sent = _read(root / "sent.jsonl")
    rej = _read(root / "refusal.jsonl")
    acc = _read(root / "accept_log.jsonl")

    per_slice: dict[str, dict] = defaultdict(lambda: {"sent": 0, "ok": 0, "rej": 0, "forms": []})
    for d in sent:
        if d.get("outcome") == "config":
            continue
        s = per_slice[d["slice"]]
        s["sent"] += 1
        s["forms"].append(f'{d["vendor"]}/{d["form"]}')
        if d.get("outcome") == "ok":
            s["ok"] += 1
        else:
            s["rej"] += 1

    per_vendor: dict[str, dict] = defaultdict(lambda: {"sent": 0, "ok": 0, "rej": 0})
    for d in sent:
        if d.get("outcome") == "config":
            continue
        v = per_vendor[d["vendor"]]
        v["sent"] += 1
        v["ok" if d.get("outcome") == "ok" else "rej"] += 1

    return {
        "totals": {
            "sent": sum(1 for d in sent if d.get("outcome") != "config"),
            "ok": len(acc),
            "refused": len(rej),
            "one_shot_rate": round(len(acc) / max(1, sum(1 for d in sent if d.get("outcome") != "config")), 2),
        },
        "per_slice": {k: {**v, "forms": v["forms"]} for k, v in per_slice.items()},
        "per_vendor": dict(per_vendor),
        "refusals": rej,
    }


def render(job_root: str | Path) -> str:
    d = summarize(job_root)
    t = d["totals"]
    L = [
        f"# 台账 · {Path(job_root).name}",
        "",
        f"外发 {t['sent']} 次 ｜ 成功 {t['ok']} ｜ 拒答 {t['refused']} ｜ 一次过率 {t['one_shot_rate']:.0%}",
        "",
        "## 每片",
        "| 片 | 外发 | 成功 | 拒 | 形态序列 |",
        "|---|---|---|---|---|",
    ]
    for k, v in sorted(d["per_slice"].items()):
        L.append(f"| {k} | {v['sent']} | {v['ok']} | {v['rej']} | {' → '.join(v['forms'])} |")
    L += ["", "## 每家", "| 家 | 外发 | 成功 | 拒 |", "|---|---|---|---|"]
    for k, v in sorted(d["per_vendor"].items()):
        L.append(f"| {k} | {v['sent']} | {v['ok']} | {v['rej']} |")
    if d["refusals"]:
        L += ["", "## 拒答明细"]
        for r in d["refusals"]:
            L.append(f"- `{r['slice']}` {r['vendor']}/{r['form']} **{r['kind']}**: {r['quote'].splitlines()[0][:120]}")
    return "\n".join(L) + "\n"
