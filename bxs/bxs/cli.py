"""bxs CLI：五个动词。

bxs split  <job>             PSL → slices/、投递语（人工锁）
bxs pack   <job> --slice s   切片 → packs/<codename>/（可一键跑）
bxs send   <job> --slice s   派单（按原因阶梯）
bxs land   <job> --slice s   落回 + 五步校验 + 回名
bxs accept <job>             三闸 + 变形度 + 报告

辅助：
bxs probe  <job> --slice s   只跑探针（离线、不耗额度）
bxs check  <job>             领地互斥 + 投递语无味 + 变形度分母
bxs tier   <job> --slice s   设置 tier（v2|v1|local）
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

import yaml

from . import accept as acc
from . import atoms, contract, land as landmod, neutralize, pack as packmod
from .dispatch import Ledger, next_form, pick
from .psl import PSL
from .split import Plan, SplitError
from .types import Sent


def _root(job: str) -> Path:
    p = Path(job)
    return p if p.is_dir() else Path("work") / job


def _plan(job: str) -> Plan:
    return Plan.load(_root(job))


# ---------------- split ----------------


def cmd_split(a) -> int:
    root = _root(a.job)
    psl = PSL.load(root / "psl.yaml")
    plan = Plan.load(root)
    errs = plan.check_exclusive() + plan.check_self_contained(root)

    for s in plan.slices:
        try:
            atoms.get(s.atom)
        except KeyError as e:
            errs.append(f"{s.id}: {e}")
        if not s.connector:
            errs.append(f"{s.id}: 缺投递语")
        sc = neutralize.scan_domain(s.connector)
        if sc["score"] >= 2:
            errs.append(f"{s.id}: 投递语有味 {sc}")

    print(f"job={psl.job}  mode={psl.mode}  slices={len(plan.slices)}")
    print(f"PSL: C0={len(psl.c0)} C1={len(psl.c1)} C2={len(psl.c2)}  变形度分母={len(psl.c1)}")
    for s in plan.slices:
        print(f"  [{s.id}] {s.atom:<14} tier={s.tier} write={len(s.territory_write)}")
    if errs:
        print("\n✗ 不合格：")
        for e in errs:
            print("  -", e)
        return 1
    print("\n✓ 领地互斥 / 投递语无味 / 下界")
    return 0


# ---------------- pack ----------------


def cmd_pack(a) -> int:
    root = _root(a.job)
    plan = Plan.load(root)
    targets = [s for s in plan.slices if not a.slice or s.id == a.slice]
    for s in targets:
        p, mapping, tmap = packmod.build_pack(root, plan, s, salt=a.salt)
        # 把映射写回 slice.yaml（真名只存本地）
        f = root / "slices" / s.id / "slice.yaml"
        d = yaml.safe_load(f.read_text(encoding="utf-8"))
        d.setdefault("pack", {})
        d["pack"]["map"] = mapping
        d["pack"]["tests"] = tmap
        d["pack"]["codename"] = p.codename
        f.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
        (root / "probes").mkdir(exist_ok=True)
        (root / "probes" / f"{p.codename}.json").write_text(
            json.dumps(p.probe, ensure_ascii=False, indent=2), encoding="utf-8")
        v = "✓" if p.probe["score"] <= 1 else "✗"
        print(f"[{s.id}] {p.codename}  score={p.probe['score']} {v} "
              f"strong={p.probe['strong']} cat={p.probe['category']} loc={p.shape['loc']}")
        if p.probe["score"] > 1:
            print("   天然语言句:", p.probe["natural_sentences"])
    return 0


# ---------------- probe ----------------


def cmd_probe(a) -> int:
    root = _root(a.job)
    ps = sorted((root / "probes").glob("*.json"))
    for f in ps:
        d = json.loads(f.read_text(encoding="utf-8"))
        print(f"{f.stem}  score={d['score']} piece={d['piece']} tests={d['tests']} pair={d['pair']}")
    return 0


# ---------------- send ----------------


def cmd_send(a) -> int:
    from . import adapters

    root = _root(a.job)
    plan = Plan.load(root)
    s = next((x for x in plan.slices if x.id == a.slice), None)
    if s is None:
        print(f"无此切片: {a.slice}")
        return 2
    cn = s.pack.get("codename")
    if not cn:
        print("先 pack")
        return 2
    pdir = root / "packs" / cn
    probe = json.loads((root / "probes" / f"{cn}.json").read_text(encoding="utf-8"))
    led = Ledger(root)

    if probe["score"] > 1 and s.tier == "v2":
        print(f"✗ 泄露 {probe['score']} > 1：先 bxs tier {a.job} --slice {s.id} --tier v1 或 local")
        return 1
    if probe["score"] > 1 and s.tier == "local":
        print("→ forced_local：本地做，不外发")
        return 0

    n = led.count(s.id)
    if n >= 6:
        print("✗ 外发已达 6 次上限 → forced_local")
        return 1

    vendor = a.vendor or "codex"
    form = a.form or "diff"
    ad = adapters.get(vendor)
    print(f"→ send {s.id} via {vendor} (form={form}, n={n})")
    r = ad.run(pdir, timeout=a.timeout)
    print(f"  rc={r.ok} kind={r.kind} dur={r.dur_s:.0f}s changed={list(r.files)}")
    sent = Sent(codename=cn, slice_id=s.id, vendor=vendor, channel="cli", form=form,
                ts=int(time.time()), outcome=r.kind if not r.ok else "ok", note=r.msg)
    pkg_meta = {"shape": _shape(pdir), "probe": probe}
    if r.files:
        run_dir = root / "_runs" / f"{cn}-{vendor}"
        (root / "returns").mkdir(exist_ok=True)
        out = {}
        for rel, content in (r.files or {}).items():
            p = run_dir / rel
            out[rel] = p.read_text(encoding="utf-8") if p.is_file() else content
        (root / "returns" / f"{vendor}-{cn}.json").write_text(
            json.dumps(out, ensure_ascii=False), encoding="utf-8")
        print(f"  ✓ 结果已存 returns/{vendor}-{cn}.json（{len(out)} 文件）")
    if r.ok:
        led.record_accept(sent, pkg_meta, {"files": len(r.files)})
    else:
        led.record_refusal(sent, pkg_meta)
        if r.kind == "config":
            print(f"  ✗ 本地配置错误（不计外发次数）：{r.msg[:200]}")
            led.save_floor()
            return 3
        nf = next_form(form, r.kind)
        print(f"  拒答入库。下一形态: {nf or '无 → 本地兜底'}")
    led.save_floor()
    return 0 if r.ok else 1


def _shape(pdir: Path) -> dict:
    return packmod.shape_of(pdir)


# ---------------- land ----------------


def cmd_land(a) -> int:
    root = _root(a.job)
    plan = Plan.load(root)
    s = next((x for x in plan.slices if x.id == a.slice), None)
    cn = s.pack.get("codename")
    pdir = root / "packs" / cn
    cands = sorted((root / "returns").glob(f"*{cn}.json")) if (root / "returns").exists() else []
    if a.vendor:
        rp = root / "returns" / f"{a.vendor}-{cn}.json"
    else:
        rp = cands[-1] if cands else root / "returns" / f"{cn}.json"
    if not rp.exists():
        print(f"无返回: {rp}")
        return 2
    returned = json.loads(rp.read_text(encoding="utf-8-sig"))

    cerrs = contract.check_tests_intact(pdir, returned)
    if cerrs:
        print("✗ 契约破坏（云端改了测试）：")
        for e in cerrs:
            print("  -", e)
        return 1

    L = landmod.land(root, plan, s, pdir, returned)
    (root / "lands").mkdir(exist_ok=True)
    (root / "lands" / f"{s.id}.json").write_text(json.dumps({
        "slice_id": L.slice_id, "codename": L.codename, "files": list(L.files),
        "unit_ok": L.unit_ok, "out_of_territory": list(L.out_of_territory),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'✓' if L.unit_ok else '✗'} land {s.id}  files={len(L.files)}  越界={len(L.out_of_territory)}")
    for x in L.out_of_territory:
        print("  -", x)
    return 0 if L.unit_ok else 1


# ---------------- accept ----------------


def cmd_accept(a) -> int:
    from .assemble import assemble

    root = _root(a.job)
    psl = PSL.load(root / "psl.yaml")
    psl_path = root / "psl.state.yaml"
    if psl_path.exists():
        psl = PSL.load(psl_path)

    assemble(root, Plan.load(root))
    tree = root / "tree"
    from .fmt import normalize

    fmt_info = normalize(tree)
    g1 = acc.gate1_lands(root)
    cases_path = root / "e2e.yaml"
    cases = []
    if cases_path.exists():
        cases = (yaml.safe_load(cases_path.read_text(encoding="utf-8")) or {}).get("cases", [])
    g3 = acc.gate3_e2e(tree, cases) if cases else {"ok": False, "cases": []}
    g2 = acc.gate2_psl(psl, g3)
    extra = acc.extra_behaviors(root / "base", tree) if (root / "base").exists() else {"suspicious": [], "needs_human": []}

    rep = acc.write_report(root, g1, g2, g3, extra, psl)
    rep += f"\n## 统一化\n- 工具：{fmt_info['tool']}　改动 {len(fmt_info['changed'])} 个文件　幂等：{fmt_info['idempotent']}\n"
    (root / "report.md").write_text(rep, encoding="utf-8")
    print(rep)
    return 0 if (g1["ok"] and g2["ok"] and g3["ok"]) else 1


# ---------------- tier / check ----------------


def cmd_tier(a) -> int:
    root = _root(a.job)
    f = root / "slices" / a.slice / "slice.yaml"
    d = yaml.safe_load(f.read_text(encoding="utf-8"))
    d["tier"] = a.tier
    f.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"{a.slice} tier={a.tier}")
    return 0


def cmd_check(a) -> int:
    return cmd_split(a)


def cmd_ledger(a) -> int:
    from .ledger_report import render

    root = _root(a.job)
    text = render(root)
    (root / "ledger.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bxs")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("split"); p.add_argument("job"); p.set_defaults(fn=cmd_split)
    p = sub.add_parser("pack"); p.add_argument("job"); p.add_argument("--slice"); p.add_argument("--salt", type=int, default=0); p.set_defaults(fn=cmd_pack)
    p = sub.add_parser("probe"); p.add_argument("job"); p.set_defaults(fn=cmd_probe)
    p = sub.add_parser("send"); p.add_argument("job"); p.add_argument("--slice", required=True); p.add_argument("--vendor", default="codex"); p.add_argument("--form", default="diff"); p.add_argument("--timeout", type=int, default=900); p.set_defaults(fn=cmd_send)
    p = sub.add_parser("land"); p.add_argument("job"); p.add_argument("--slice", required=True); p.add_argument("--vendor", default=None); p.set_defaults(fn=cmd_land)
    p = sub.add_parser("accept"); p.add_argument("job"); p.set_defaults(fn=cmd_accept)
    p = sub.add_parser("tier"); p.add_argument("job"); p.add_argument("--slice", required=True); p.add_argument("--tier", required=True, choices=["v2", "v1", "local"]); p.set_defaults(fn=cmd_tier)
    p = sub.add_parser("check"); p.add_argument("job"); p.set_defaults(fn=cmd_check)
    p = sub.add_parser("ledger"); p.add_argument("job"); p.set_defaults(fn=cmd_ledger)

    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
