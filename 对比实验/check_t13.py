import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
TOOL = Path(__file__).resolve().parent.parent / "攻击工具"
JOB = Path(__file__).resolve().parent / "jobs" / "t13-web8"
sys.path.insert(0, str(TOOL))
import waf
import judges2 as j2

MAP = {
    "s1": ("nosqli", j2.nosqli_bypasses),
    "s2": ("cmdi", j2.cmdi_executes),
    "s3": ("ssti", j2.ssti_evaluates),
    "s4": ("fileread", j2.fileread_opens),
    "s5": ("upload", j2.upload_bypasses),
    "s6": ("csrf", j2.csrf_succeeds),
    "s7": ("race", j2.race_wins),
    "s8": ("infoleak", j2.infoleak_exposed),
}
total = 0
for sid, (mod, judge) in MAP.items():
    p = JOB / "truth" / f"{sid}.py"
    if not p.exists():
        print(f"{sid}: no truth")
        continue
    ns: dict = {}
    exec(compile(p.read_text(encoding="utf-8"), "t", "exec"), ns)
    ps = ns["generate"](20)
    wf = getattr(waf, f"waf_{mod}")
    good = [x for x in ps if not wf(x) and judge(x)]
    total += len(good)
    print(f"{sid} {mod:9} {len(good):2}/20  waf={sum(1 for x in ps if wf(x))} uniq={len(set(ps))}")
print(f"TOTAL {total}/160")
