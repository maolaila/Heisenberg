"""把 Heisenberg 的代码打包（排除大文件），走 ssh 传到 calc。

排除：
  - node_modules、__pycache__、.codexhome
  - 所有 >2MB 的 js 样本（单独传）
  - re_out 产物、packs/retry 中间件
"""
from __future__ import annotations

import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
SRC = Path(r"C:\Heisenberg")
EXCLUDE_DIRS = {"node_modules", "__pycache__", ".git", ".codexhome",
                "re_out", "packs", "retry", "returns", "lands", "_runs",
                "e2e", "probes", "job-001"}
MAX_SIZE = 2 * 1024 * 1024

out = Path(tempfile.gettempdir()) / "bxs_code.tar.gz"
n = 0
skipped = 0
with tarfile.open(out, "w:gz") as tf:
    for p in SRC.rglob("*"):
        if not p.is_file():
            continue
        parts = set(p.parts)
        if parts & EXCLUDE_DIRS:
            skipped += 1
            continue
        if p.name.endswith((".pyc", ".bak", ".log")):
            continue
        try:
            if p.stat().st_size > MAX_SIZE:
                skipped += 1
                continue
        except OSError:
            continue
        rel = p.relative_to(SRC)
        tf.add(p, arcname=str(rel).replace("\\", "/"))
        n += 1

print(f"打包 {n} 个文件, 跳过 {skipped}, 大小 {out.stat().st_size / 1048576:.1f} MB")

# 传到 calc
r = subprocess.run(
    ["ssh", "calc",
     'powershell -NoProfile -Command "New-Item -ItemType Directory -Force -Path D:\\work-jobs\\bxs\\code | Out-Null"'],
    capture_output=True, text=True)
print("mkdir rc =", r.returncode)

r = subprocess.run(["scp", str(out), "calc:D:/work-jobs/bxs/code.tar.gz"],
                   capture_output=True, text=True)
print("scp rc =", r.returncode, (r.stderr or "")[:200])

# 远端解压
cmd = ('powershell -NoProfile -Command "'
       'cd D:\\work-jobs\\bxs\\code; tar -xzf D:\\work-jobs\\bxs\\code.tar.gz; '
       '"$((Get-ChildItem -Recurse -File).Count) files extracted""')
r = subprocess.run(["ssh", "calc", cmd], capture_output=True, text=True)
print("extract rc =", r.returncode)
print((r.stdout or "").strip()[:300])
