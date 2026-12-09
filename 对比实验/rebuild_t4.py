"""重建 t4 但保留已落回的成果（base/loop.py, base/guard.py）。"""

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jobs_code

ROOT = Path(__file__).resolve().parent
JOB = ROOT / "jobs" / "t4-poison"

keep = {}
for f in ("loop.py", "guard.py"):
    p = JOB / "base" / f
    if p.exists():
        keep[f] = p.read_text(encoding="utf-8")

job = jobs_code.build_t4()
for f, code in keep.items():
    (job / "base" / f).write_text(code, encoding="utf-8")
print("rebuilt; kept:", list(keep), "runtime:", (job / "base" / "runtime.py").exists())
