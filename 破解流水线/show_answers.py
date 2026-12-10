import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

p = Path(sys.argv[2] if len(sys.argv) > 2 else
         r"D:\work-jobs\bxs\code\破解流水线\re_out\cloud_answers2.json")
if not p.exists():
    p = Path(__file__).resolve().parent / "re_out" / "cloud_answers2.json"
d = json.loads(p.read_text(encoding="utf-8"))

only = sys.argv[1] if len(sys.argv) > 1 else None
for q, v in d.items():
    if only and q != only:
        continue
    print("=" * 78)
    print("Q:", q)
    for who, a in v["answers"].items():
        print(f"\n----- {who} ({a['elapsed']}s, {len(a['text'])} chars) -----")
        print(a["text"])
