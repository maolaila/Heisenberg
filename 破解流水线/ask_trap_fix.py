"""重跑问 claude，但把完整回答落盘（上次输出被截断）。
直接复用 cloud_answers7 的 prompt，问一次，把全文写文件。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

src = Path(__file__).resolve().parent / "re_out" / "cloud_answers7.json"
d = json.loads(src.read_text(encoding="utf-8"))
# cloud_answers7 里只存了 {claude:{elapsed,text}}，prompt 在 ask_cloud7.py 里
prompt = d["claude"].get("prompt")
if not prompt:
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "ask7", str(Path(__file__).resolve().parent / "ask_cloud7.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    prompt = m.PROMPT

# 追加一句，要求它把前面的分析也重述，并给单一入口点的精确补丁
prompt2 = prompt + """

IMPORTANT: I only received the tail of your previous answer (from section 4 onward).
You mentioned a "trap" and `F6[40]`, which I never described to you — so you clearly
found the real mechanism. Please answer from the top again, and be explicit:

0. Quote the exact code you want me to change (the "trap"), with enough surrounding
   context that I can find it with a plain text search.
1. Explain in 3 sentences why `F6[40]` is the decoy and why neutralizing the trap is
   the root-cause fix.
2. Give the exact before/after for that ONE place.
3. Confirm there is exactly one place to edit (not 125).
4. State whether the change is safe when the trap fires before vs after the object
   is populated.

Keep it under 120 lines but do not omit any of the code."""

exe = r"C:\Users\pony\AppData\Roaming\npm\claude.cmd"
cmd = [exe, "-p", "--permission-mode", "acceptEdits",
       "--dangerously-skip-permissions", "--output-format", "text",
       "--model", "claude-opus-5-5"]

print("asking claude (full answer)...", flush=True)
t0 = time.time()
p = subprocess.run(cmd, input=prompt2, capture_output=True, text=True, timeout=900,
                   cwd=r"D:\work-jobs\bxs", encoding="utf-8", errors="replace")
txt = ((p.stdout or "") + (p.stderr or "")).strip()
print(f"  {len(txt)} chars, {round(time.time()-t0,1)}s", flush=True)

out = Path(__file__).resolve().parent / "re_out" / "claude_trap_fix.md"
out.write_text(txt, encoding="utf-8")
print(f"\n-> {out}\n", flush=True)
print(txt)
