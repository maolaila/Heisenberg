"""一键复现：从零跑通一单（可选 --cloud 才真的调云端）。

用法：
  python -m bxs.run_one jobs/job-001              # 只用 known_fix 模拟云端（零额度）
  python -m bxs.run_one jobs/job-001 --cloud      # 真的发给 codex / claude
"""

from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

import yaml

from . import accept as acc
from . import calib, contract, land as landmod, pack as packmod
from .assemble import assemble
from .dispatch import Ledger
from .psl import PSL
from .split import Plan
from .types import Sent

ARTEFACTS = ("packs", "probes", "returns", "lands", "tree", "_runs")


def clean(job: Path) -> None:
    """重置到"起点"：删全部产物，并用 start/ 覆盖 base/（job-001 跑过一轮后 base 已修好）。"""
    for name in ARTEFACTS:
        shutil.rmtree(job / name, ignore_errors=True)
    for name in ("sent.jsonl", "refusal.jsonl", "accept_log.jsonl", "floor.json",
                 "report.md", "ledger.md", "psl.state.yaml"):
        (job / name).unlink(missing_ok=True)
    start = job / "start"
    if start.is_dir():
        (job / "base").mkdir(exist_ok=True)
        for f in start.glob("*.py"):
            shutil.copy2(f, job / "base" / f.name)


def run(job: Path, cloud: bool = False, order: list[str] | None = None,
        vendors: list[str] | None = None) -> int:
    job = Path(job).resolve()
    clean(job)
    t0 = time.time()

    print(f"== 1/6 split  {job.name}")
    plan = Plan.load(job)
    psl = PSL.load(job / "psl.yaml")
    errs = plan.check_exclusive() + plan.check_self_contained(job)
    if errs:
        print("✗ 拆分不合格:", errs)
        return 2

    print("== 2/6 pack + probe")
    for s in plan.slices:
        p, mapping, tmap = packmod.build_pack(job, plan, s)
        f = job / "slices" / s.id / "slice.yaml"
        d = yaml.safe_load(f.read_text(encoding="utf-8"))
        d["pack"] = {**(d.get("pack") or {}), "map": mapping, "tests": tmap, "codename": p.codename}
        f.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
        (job / "probes").mkdir(exist_ok=True)
        (job / "probes" / f"{p.codename}.json").write_text(
            json.dumps(p.probe, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"   {s.id} {p.codename} leak={p.probe['score']} loc={p.shape['loc']}")

    print("== 3/6 calibrate (red / green / mutant)")
    if calib.calibrate(job) != 0:
        print("✗ 双向标定失败")
        return 3

    print("== 4/6 dispatch")
    plan = Plan.load(job)
    led = Ledger(job)
    seq = order or [s.id for s in plan.slices]
    vs = vendors or (["codex", "claude"] if cloud else [])
    for i, sid in enumerate(seq):
        s = next(x for x in plan.slices if x.id == sid)
        cn = s.pack["codename"]
        pdir = job / "packs" / cn
        vendor = vs[i % len(vs)] if vs else "mock"
        if cloud:
            from . import adapters

            r = adapters.get(vendor).run(pdir, timeout=900)
            if not r.ok:
                print(f"   {sid} {vendor}: {r.kind} — 停")
                return 4
            run_dir = job / "_runs" / f"{cn}-{vendor}"
            returned = {}
            for rel in r.files:
                p = run_dir / rel
                if p.is_file():
                    returned[rel] = p.read_text(encoding="utf-8")
            sent = Sent(cn, sid, vendor, "cli", "diff", int(time.time()), "ok")
            led.record_sent(sent, {"shape": packmod.shape_of(pdir)})
            led.record_accept(sent, {"shape": packmod.shape_of(pdir)}, {"files": len(returned)})
        else:
            tgt = next((pdir / "pkg").glob("target.*"))
            returned = {f"pkg/{tgt.name}": s.known_fix}
        if contract.check_tests_intact(pdir, returned):
            print(f"   {sid} 契约被破坏")
            return 5
        L = landmod.land(job, plan, s, pdir, returned)
        (job / "lands").mkdir(exist_ok=True)
        (job / "lands" / f"{sid}.json").write_text(json.dumps({
            "slice_id": L.slice_id, "codename": L.codename, "files": list(L.files),
            "unit_ok": L.unit_ok, "out_of_territory": list(L.out_of_territory)}), encoding="utf-8")
        print(f"   {sid} ← {vendor}  land={'ok' if L.unit_ok else 'bad'} files={len(L.files)}")
        if not L.unit_ok:
            return 5
    led.save_floor()

    print("== 5/6 assemble + accept")
    assemble(job, plan)
    from .fmt import normalize

    fmt_info = normalize(job / "tree")
    cases = (yaml.safe_load((job / "e2e.yaml").read_text(encoding="utf-8")) or {}).get("cases", [])
    g1 = acc.gate1_lands(job)
    g3 = acc.gate3_e2e(job / "tree", cases)
    g2 = acc.gate2_psl(psl, g3)
    extra = acc.extra_behaviors(job / "base", job / "tree")
    rep = acc.write_report(job, g1, g2, g3, extra, psl)
    rep += f"\n## 统一化\n- 工具：{fmt_info['tool']}　改动 {len(fmt_info['changed'])} 个文件　幂等：{fmt_info['idempotent']}\n"
    (job / "report.md").write_text(rep, encoding="utf-8")

    print("== 6/6 ledger")
    from .ledger_report import render

    (job / "ledger.md").write_text(render(job), encoding="utf-8")

    print(rep)
    ok = g1["ok"] and g2["ok"] and g3["ok"]
    print(f"结论：{'通过' if ok else '不通过'}（{time.time() - t0:.1f}s）")
    return 0 if ok else 1


if __name__ == "__main__":
    args = sys.argv[1:]
    cloud = "--cloud" in args
    args = [a for a in args if a != "--cloud"]
    sys.exit(run(args[0] if args else "jobs/job-001", cloud=cloud))
