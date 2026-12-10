"""启动 BF16 原版下载（后台）+ 验证仓库存在。"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
DEST = Path(r"D:\models\llm\qwen4-35b-a3b-bf16")
DEST.mkdir(parents=True, exist_ok=True)
LOG = Path(r"D:\work-jobs\bxs\logs\hf-download.log")
LOG.parent.mkdir(parents=True, exist_ok=True)

# 候选仓库（按优先级）
CANDIDATES = [
    "Quat3rnion/Qwen4-35B-A3B-BF16-abliterated",
    "Qwen/Qwen4-35B-A3B",
]

print("=== 检查仓库是否存在")
from huggingface_hub import HfApi
api = HfApi()
chosen = None
for repo in CANDIDATES:
    try:
        info = api.model_info(repo)
        files = [s.rfilename for s in (info.siblings or [])]
        safet = [f for f in files if f.endswith(".safetensors")]
        print(f"  OK   {repo}  ({len(files)} 文件, {len(safet)} safetensors)")
        if safet and chosen is None:
            chosen = repo
    except Exception as e:
        print(f"  MISS {repo}  ({str(e)[:60]})")

if not chosen:
    print("\n!! 没有可用仓库")
    sys.exit(1)

print(f"\n选择: {chosen}")
print(f"目标: {DEST}")
print(f"日志: {LOG}")

# 后台启动（脱离 SSH）
env_line = "set HF_HUB_ENABLE_HF_TRANSFER=1 && "
cmd = (f'cmd.exe /c "{env_line}hf download {chosen} '
       f'--local-dir {DEST} --include *.json *.safetensors *.txt '
       f'> {LOG} 2>&1"')
import subprocess as sp
ps = ("$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create "
      f"-Arguments @{{ CommandLine = '{cmd}'; CurrentDirectory = 'D:\\work-jobs\\bxs' }}; "
      '"rc=$($r.ReturnValue) pid=$($r.ProcessId)"')
b64 = __import__("base64").b64encode(ps.encode("utf-16-le")).decode()
r = sp.run(["ssh", "calc",
            f"powershell -NoProfile -NonInteractive -EncodedCommand {b64}"],
           capture_output=True, text=True, encoding="utf-8", errors="replace")
print("\n启动:", (r.stdout or r.stderr).strip()[:200])
