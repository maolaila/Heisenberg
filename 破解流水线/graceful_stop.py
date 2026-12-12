"""
graceful_stop.py: 通知 claude 保存工作成果并安全停机。

做法：用 --continue 续当前会话，发一条"收尾"指令，让它：
  1. 把当前进度写进 notes/PROGRESS.md
  2. 把"试过但失败"的方案也写进去（换号后最有价值）
  3. 记录当前最佳候选是哪个
  4. 输出 <STATUS>PAUSED</STATUS>
不给它新任务，只让它收尾。
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

WORKDIR = r"D:\bxs495b"
LOGDIR = Path(r"D:\work-jobs\bxs\handoff\driver")
LOGDIR.mkdir(parents=True, exist_ok=True)

PROMPT = r"""PAUSE NOW. Do not start any new work. Do not run any more browser tests.

We are switching accounts and need a clean handover. Before you stop, write everything a
fresh session needs to continue without repeating your work.

Write/update these, then stop:

1. `notes/PROGRESS.md` — append a final block titled `## HANDOVER` containing:
   - the single best candidate right now (which `out/rX` directory, and why it is the best)
   - the exact current failure: file, line, column, message, and what expression fails
   - what you changed relative to `original/` to get there, as a short ordered list
     (which tool/script, what it does, in what order)
   - **the approaches you tried that did NOT work**, each with one line on why it failed
     (this is the most valuable part — the next session must not repeat them)
   - what you believe the next concrete step is, and the evidence that points there
   - any environment facts worth keeping (ports, model path, timing, quirks)

2. `notes/ISSUE.md` — make sure the current blocker section is up to date with the numbers
   you actually measured. Replace stale claims rather than appending.

3. If `notes/SMALL-MODEL.md` exists, make sure the settings→score table reflects what you
   actually measured. If it does not exist yet, note in HANDOVER that Part B has not started.

4. Leave every `out/rX` directory in place. Do not clean up.

Rules:
- No new experiments. No browser runs. This is bookkeeping only.
- Every number you write must be one you actually measured.
- Then end your response with exactly: `<STATUS>PAUSED</STATUS>`

After that, stop. A new session will read `notes/PROGRESS.md` and continue.
"""

exe = r"C:\Users\pony\AppData\Roaming\npm\claude.cmd"
cmd = [exe, "-p", "--output-format", "text", "--model", "claude-opus-5-5",
       "--allowedTools", "Read,Glob,Grep,Edit,Write",
       "--disallowedTools", "Bash,WebFetch,WebSearch,Task,Agent",
       "--add-dir", WORKDIR,
       "--dangerously-skip-permissions", "--continue"]

env = dict(os.environ)
env["NO_COLOR"] = "1"
env["CLAUDE_CODE_USE_POWERSHELL_TOOL"] = "1"

print("=" * 72)
print("GRACEFUL STOP — bookkeeping only, no new work")
print("=" * 72, flush=True)

t0 = time.time()
try:
    p = subprocess.run(cmd, input=PROMPT, capture_output=True, text=True,
                       timeout=900, cwd=WORKDIR, encoding="utf-8",
                       errors="replace", env=env)
    txt = ((p.stdout or "") + (p.stderr or "")).strip()
    rc = p.returncode
except subprocess.TimeoutExpired as e:
    body = e.stdout or ""
    if isinstance(body, bytes):
        body = body.decode("utf-8", "replace")
    txt = f"TIMEOUT\n{body}"
    rc = -1

el = round(time.time() - t0, 1)
(LOGDIR / "graceful-stop.md").write_text(
    f"# graceful stop\nelapsed {el}s rc {rc} {len(txt)} chars\n\n---\n\n{txt}\n",
    encoding="utf-8")

print(f"\n耗时 {el}s, rc={rc}")
print("=" * 72)
print(txt)
print("=" * 72)

st = re.search(r"<STATUS>(\w+)</STATUS>", txt)
print(f"\n状态: {st.group(1) if st else 'NONE（可能没输出标记，需检查）'}")

# 打印 HANDOVER
prog = Path(WORKDIR) / "notes" / "PROGRESS.md"
if prog.exists():
    content = prog.read_text(encoding="utf-8")
    print("\n" + "=" * 72)
    print("notes/PROGRESS.md")
    print("=" * 72)
    print(content)
    print(f"\n(PROGRESS 共 {len(content.splitlines())} 行)")
