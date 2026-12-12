import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
p = Path(r"D:\work-jobs\bxs\logs\ht5.log")
if not p.exists():
    print("no log")
    sys.exit(0)
txt = p.read_bytes().decode("utf-8", "replace")
for line in txt.splitlines():
    low = line
    if ("exception" in low or "TypeError" in low or "final:" in low
            or "best" in low or "VERDICT" in low):
        print(low)
