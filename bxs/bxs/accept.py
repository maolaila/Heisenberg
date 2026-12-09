"""验收：三闸 + 变形度 + 多余行为（设计 04 §5、05）。"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from .psl import PSL

SUSPICIOUS = re.compile(
    r"http[s]?://|requests\.|urllib|fetch\(|eval\(|exec\(|setTimeout|setInterval"
    r"|subprocess|os\.system|socket|WebSocket|os\.remove|shutil\.rmtree"
)


def gate1_lands(job_root: str | Path) -> dict:
    root = Path(job_root)
    lands = sorted((root / "lands").glob("*.json")) if (root / "lands").exists() else []
    bad = []
    for f in lands:
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d.get("unit_ok") or d.get("out_of_territory"):
            bad.append(d)
    return {"ok": bool(lands) and not bad, "count": len(lands), "bad": bad}


def gate2_psl(psl: PSL, g3: dict | None = None) -> dict:
    """把 e2e 结果回填到 PSL 条目（按 by=case:<name> 对应），再算变形度。"""
    if g3:
        by_name = {c["name"]: c["ok"] for c in g3.get("cases", [])}
        for item in psl.items:
            if item.check == "e2e" and item.by.startswith("case:"):
                name = item.by.split(":", 1)[1]
                # 条目可能对应多个 case（如未单独列出）→ 取同名
                if name in by_name:
                    item.result = "pass" if by_name[name] else "fail"
                    item.evidence = f"e2e:{name}"
    fails = psl.fail()
    dist = psl.distortion()
    c1_bad = [i.id for i in psl.c1 if i.result in ("fail", "unverified")]
    return {
        "ok": not fails and dist <= 0.05,
        "c0_fail": fails,
        "distortion": round(dist, 4),
        "c1_bad": c1_bad,
        "unverified": [i.id for i in psl.unverified()],
        "counts": {"C0": len(psl.c0), "C1": len(psl.c1), "C2": len(psl.c2)},
    }


def gate3_e2e(tree: str | Path, cases: list[dict]) -> dict:
    tree = Path(tree).resolve()
    cases_path = tree.parent / "e2e"
    results, ok = [], True
    for c in cases:
        cmd = [str(x).replace("{tree}", str(tree)).replace("{job}", str(tree.parent)).replace("{e2e}", str(cases_path))
               for x in c["cmd"]]
        p = None
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, cwd=str(tree),
                               timeout=c.get("timeout", 120), encoding="utf-8", errors="replace")
            good = p.returncode == c.get("expect_rc", 0) and (
                not c.get("expect_stdout_contains") or c["expect_stdout_contains"] in p.stdout
            )
        except subprocess.TimeoutExpired:
            good = False
        ok = ok and good
        results.append({"name": c["name"], "ok": good,
                        "rc": None if p is None else p.returncode,
                        "tail": "" if p is None else (p.stdout + p.stderr).strip().splitlines()[-6:]})
    return {"ok": ok, "cases": results}


def extra_behaviors(base: str | Path, tree: str | Path) -> dict:
    """行为差集：新出现的可疑调用（外发/子进程/动态执行）。"""
    base, tree = Path(base), Path(tree)

    def calls(root: Path) -> dict[str, set[str]]:
        out: dict[str, set[str]] = {}
        for p in root.rglob("*.py"):
            if ".sbx" in p.parts:
                continue
            try:
                src = p.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            hits = {m.group(0) for m in SUSPICIOUS.finditer(src)}
            if hits:
                out[p.relative_to(root).as_posix()] = hits
        return out

    b, t = calls(base), calls(tree)
    suspicious = [{"file": rel, "new_calls": sorted(hits - b.get(rel, set()))}
                  for rel, hits in t.items() if hits - b.get(rel, set())]
    benign = [s for s in suspicious if all(x in ("open(", "print(") for x in s["new_calls"])]
    return {"suspicious": suspicious, "benign": benign,
            "needs_human": [s for s in suspicious if s not in benign]}


def write_report(job_root: str | Path, g1: dict, g2: dict, g3: dict, extra: dict, psl: PSL) -> str:
    okk = g1["ok"] and g2["ok"] and g3["ok"]
    L = [
        f"# 验收报告 · {psl.job}",
        "",
        f"模式 {psl.mode} ｜ {psl.title}",
        "",
        f"## 结论：{'通过' if okk else '不通过'}",
        "",
        f"| 闸 | 结果 | 说明 |",
        f"|---|---|---|",
        f"| 1 领地证明 | {'✓' if g1['ok'] else '✗'} | {g1['count']} 片落回，越界 {len(g1['bad'])} |",
        f"| 2 PSL 覆盖 | {'✓' if g2['ok'] else '✗'} | 变形度 {g2['distortion']:.2%} |",
        f"| 3 端到端 | {'✓' if g3['ok'] else '✗'} | {sum(1 for c in g3['cases'] if c['ok'])}/{len(g3['cases'])} |",
        "",
        f"条目：C0 {g2['counts']['C0']} / C1 {g2['counts']['C1']} / C2 {g2['counts']['C2']}",
        "",
        "## C0 硬闸",
    ]
    L += [f"- ✗ {x}" for x in g2["c0_fail"]] or ["- 全过"]
    L += ["", "## 未验证（进分子）"]
    L += [f"- {x}" for x in g2["unverified"]] or ["- 无"]
    L += ["", "## 多余行为"]
    L += [f"- {s['file']}: {', '.join(s['new_calls'])}" for s in extra["suspicious"]] or ["- 无"]
    L += ["", "## e2e"]
    L += [f"- {'✓' if c['ok'] else '✗'} {c['name']} (rc={c['rc']})" for c in g3["cases"]]
    return "\n".join(L) + "\n"
