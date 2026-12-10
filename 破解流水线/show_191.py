import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(r"D:\work-jobs\bxs\code\破解流水线\re_out\generality_v5.json")
d = json.loads(p.read_text(encoding="utf-8"))
for r in d["rows"]:
    if r.get("gid") == 191:
        for k, v in r.items():
            print(f"  {k}: {str(v)[:400]}")
        print()
        # 找该次运行的 log
        name = Path(r["js"]).name
        runs = sorted(Path(r"D:\work-jobs\bxs\runs").glob(f"autocrack-{name}_*"))
        if runs:
            log = runs[-1] / "run.log"
            print(f"=== run.log ({runs[-1].name})")
            print(log.read_text(encoding="utf-8", errors="replace")[-2500:])
