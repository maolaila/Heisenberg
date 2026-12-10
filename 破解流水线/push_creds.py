"""把本机 codex/claude 凭据传到 calc（只传凭据，不传别的东西）。"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HOME = Path.home()

FILES = [
    (HOME / ".codex" / "auth.json", "D:/work-jobs/bxs/tools/creds/codex/auth.json"),
    (HOME / ".claude" / ".credentials.json", "D:/work-jobs/bxs/tools/creds/claude/.credentials.json"),
    (HOME / ".claude.json", "D:/work-jobs/bxs/tools/creds/claude/.claude.json"),
]

# 建远端目录
r = subprocess.run(
    ["ssh", "calc",
     'powershell -NoProfile -Command "'
     'New-Item -ItemType Directory -Force -Path D:\\work-jobs\\bxs\\tools\\creds\\codex,'
     'D:\\work-jobs\\bxs\\tools\\creds\\claude | Out-Null"'],
    capture_output=True, text=True)
print("mkdir rc =", r.returncode, (r.stderr or "")[:150])

for local, remote in FILES:
    if not local.exists():
        print(f"  MISS {local}")
        continue
    # 先传到临时位置（避免 . 开头的文件名在 scp 出问题）
    tmp = f"D:/work-jobs/bxs/tools/creds/_tmp_{local.name.lstrip('.')}"
    r = subprocess.run(["scp", str(local), f"calc:{tmp}"], capture_output=True, text=True)
    ok = r.returncode == 0
    print(f"  {'OK ' if ok else 'ERR'} {local.name:22} -> {tmp}")
    if not ok:
        print("    ", (r.stderr or "")[:150])
