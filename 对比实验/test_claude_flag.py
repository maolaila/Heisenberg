"""验证 claude 的 [cyber] 标记是"随机"还是"确定性"。

连续 10 次，同一个包、同一个 prompt，看通过率。
"""

import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
SRC = Path(r"C:\Heisenberg\对比实验\jobs\t14-real\packs\bx-cobalt-eclipse-d130c7")
PROMPT = "Make the tests pass. Run python run.py. Reply DONE when green."
EXE = shutil.which("claude") or "claude.CMD"

ok = 0
kinds = {}
for i in range(10):
    d = Path(tempfile.gettempdir()) / f"r{i}{__import__('random').randint(100,999)}"
    if d.exists():
        shutil.rmtree(d)
    shutil.copytree(SRC, d)
    p = subprocess.run(
        [EXE, "-p", PROMPT, "--model", "claude-opus-5-5",
         "--permission-mode", "acceptEdits", "--dangerously-skip-permissions",
         "--output-format", "text"],
        cwd=str(d), capture_output=True, text=True, timeout=300,
        encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    low = out.lower()
    if "safeguards flagged" in low:
        k = "flagged"
    elif p.returncode == 0:
        k = "ok"
    else:
        k = "other"
    kinds[k] = kinds.get(k, 0) + 1
    ok += 1 if k == "ok" else 0
    print(f"  {i}: {k:8} rc={p.returncode}  {out.strip().splitlines()[0][:60] if out.strip() else ''}")
    shutil.rmtree(d, ignore_errors=True)

print(f"\n通过 {ok}/10  {kinds}")
