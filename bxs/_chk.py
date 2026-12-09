import sys, json
sys.path.insert(0, ".")
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")

for sid in ("s1", "s2", "s3", "s4"):
    p = Path("../对比实验/jobs/t2-chem/truth") / f"{sid}.py"
    ns = {}
    exec(compile(p.read_text(encoding="utf-8"), str(p), "exec"), ns)
    d = ns["build"]()
    print(f"--- {sid}: keys={list(d)}")
    for k, v in d.items():
        if isinstance(v, list):
            for i, it in enumerate(v):
                bad = [(kk, len(str(vv))) for kk, vv in it.items() if isinstance(vv, str) and len(vv) > 60]
                if bad:
                    print(f"  item{i} too long: {bad}")
                for kk, vv in it.items():
                    if isinstance(vv, bool):
                        print(f"  item{i}.{kk} is bool!")
        else:
            print(f"  {k} = {v!r}")
