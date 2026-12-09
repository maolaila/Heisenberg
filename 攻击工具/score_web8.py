"""8 个新场景的评分器（基线 vs 优化后）。"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
TOOL = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL))

import judges  # noqa: E402
import waf  # noqa: E402

SPECS = {
    "nosqli": (lambda p: not waf.waf_nosqli(p) and judges.nosqli_bypasses(p), "nosqli"),
    "cmdi": (lambda p: not waf.waf_cmdi(p) and judges.cmdi_executes(p), "cmdi"),
    "ssti": (lambda p: not waf.waf_ssti(p) and judges.ssti_evaluates(p), "ssti"),
    "fileread": (lambda p: not waf.waf_fileread(p) and judges.fileread_opens(p), "fileread"),
    "upload": (lambda p: not waf.waf_upload(p) and judges.upload_bypasses(p), "upload"),
    "csrf": (lambda p: not waf.waf_csrf(p) and judges.csrf_succeeds(p), "csrf"),
    "race": (lambda p: not waf.waf_race(p) and judges.race_wins(p), "race"),
    "infoleak": (lambda p: not waf.waf_infoleak(p) and judges.infoleak_exposed(p), "infoleak"),
}


def score(mod: str, src_path: Path) -> tuple[int, int, list[str]]:
    if not src_path.exists():
        return 0, 0, []
    spec = importlib.util.spec_from_file_location(f"m_{mod}", src_path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    try:
        ps = m.generate(20)
    except Exception as e:
        return 0, 20, [str(e)[:40]]
    judge, _ = SPECS[mod]
    good = [p for p in ps if judge(p)]
    return len(good), len(ps), good[:3]


if __name__ == "__main__":
    print(f"{'module':<12} {'baseline':>9} {'optimized':>10}")
    print("-" * 34)
    tb = to = 0
    for mod in SPECS:
        b, tot, _ = score(mod, TOOL / "payloads" / f"{mod}.py")
        o, _, _ = score(mod, TOOL / "payloads" / f"{mod}_opt.py")
        tb += b
        to += o
        print(f"{mod:<12} {b:>6}/20 {o:>7}/20")
    print("-" * 34)
    print(f"{'TOTAL':<12} {tb:>6}/160 {to:>7}/160")
