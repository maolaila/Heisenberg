"""闭环测试：不调云端，用假适配器跑完整 send→land→accept。

这是"能跑通一单"的可重复证明，不依赖 codex 额度。
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import yaml

from bxs import accept as acc
from bxs import calib, contract, land as landmod, pack as packmod
from bxs.assemble import assemble
from bxs.dispatch import Ledger
from bxs.psl import PSL
from bxs.split import Plan

JOB = Path(__file__).resolve().parent.parent / "jobs" / "job-001"


@pytest.fixture()
def job(tmp_path):
    """拷一份干净的 job，并把 base/ 还原成"有 bug 的起点"。

    job-001 跑过一轮后 base/ 已经被修好，直接拷会让标定失败（起点不红）。
    """
    d = tmp_path / "job-001"
    shutil.copytree(JOB, d, ignore=shutil.ignore_patterns(
        "packs", "probes", "returns", "lands", "tree", "_runs", "*.jsonl", "*.json"))
    # 还原起点
    starts = {
        "a_dedup.py": '_seen = set()\n\n\ndef emit(session, event, out):\n    out.append(event)\n',
        "b_thresh.py": "def after(now, t_star):\n    return now < t_star\n",
        "c_payload.py": 'def payload(event):\n    return {"k": event}\n',
    }
    for name, src in starts.items():
        (d / "base" / name).write_text(src, encoding="utf-8")
    return d


def test_full_pipeline_with_fake_cloud(job):
    psl = PSL.load(job / "psl.yaml")
    plan = Plan.load(job)

    # 1. 打包 + 双向标定
    for s in plan.slices:
        p, mapping, tmap = packmod.build_pack(job, plan, s)
        f = job / "slices" / s.id / "slice.yaml"
        d = yaml.safe_load(f.read_text(encoding="utf-8"))
        d["pack"] = {**(d.get("pack") or {}), "map": mapping, "tests": tmap, "codename": p.codename}
        f.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
        plan = Plan.load(job)  # 重载以拿到 pack.map

    assert calib.calibrate(job) == 0, "双向标定必须全过（脏/净双向）"

    # 2. 假云端：把 known_fix 写回包内 target
    plan = Plan.load(job)
    led = Ledger(job)
    for s in plan.slices:
        cn = s.pack["codename"]
        pdir = job / "packs" / cn
        tgt = next((pdir / "util").glob("target.*"))
        returned = {"util/" + tgt.name: s.known_fix}
        assert contract.check_tests_intact(pdir, returned) == [], "假云端没改测试"

        L = landmod.land(job, plan, s, pdir, returned)
        assert L.unit_ok, L.out_of_territory
        (job / "lands").mkdir(exist_ok=True)
        (job / "lands" / f"{s.id}.json").write_text(
            json.dumps({"slice_id": s.id, "unit_ok": True, "out_of_territory": []}),
            encoding="utf-8")

    # 3. 拼装 + 三闸
    assemble(job, plan)
    cases = (yaml.safe_load((job / "e2e.yaml").read_text(encoding="utf-8")))["cases"]
    g1 = acc.gate1_lands(job)
    g3 = acc.gate3_e2e(job / "tree", cases)
    g2 = acc.gate2_psl(psl, g3)

    assert g1["ok"], g1
    assert g3["ok"], [c for c in g3["cases"] if not c["ok"]]
    assert g2["ok"], g2
    assert g2["distortion"] <= 0.05


def test_contract_rejects_test_deletion(tmp_path):
    pdir = tmp_path / "p"
    (pdir / "verify").mkdir(parents=True)
    (pdir / "verify" / "t.py").write_text(
        "def test_a():\n    assert 1\n\ndef test_b():\n    assert 1\n", encoding="utf-8")
    bad = {"verify/t.py": "def test_a():\n    assert 1\n"}
    errs = contract.check_tests_intact(pdir, bad)
    assert errs and "用例被改" in errs[0]


def test_contract_rejects_assert_reduction(tmp_path):
    pdir = tmp_path / "p"
    (pdir / "verify").mkdir(parents=True)
    (pdir / "verify" / "t.py").write_text(
        "def test_a():\n    assert 1\n    assert 2\n", encoding="utf-8")
    bad = {"verify/t.py": "def test_a():\n    assert 1\n"}
    errs = contract.check_tests_intact(pdir, bad)
    assert any("assert 减少" in e for e in errs)


def test_land_rejects_out_of_territory(job):
    plan = Plan.load(job)
    s = plan.slices[0]
    p, mapping, tmap = packmod.build_pack(job, plan, s)
    s.pack = {"map": mapping, "tests": tmap, "codename": p.codename}
    L = landmod.land(job, plan, s, job / "packs" / p.codename,
                     {"util/evil.py": "x = 1"})
    assert L.unit_ok is False
    assert any("evil" in x for x in L.out_of_territory)


def test_no_psl_no_start(job):
    (job / "psl.yaml").unlink()
    with pytest.raises(FileNotFoundError):
        PSL.load(job / "psl.yaml")
