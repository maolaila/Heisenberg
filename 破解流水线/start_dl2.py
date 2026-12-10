"""用 Python 模块方式下载 BF16（不依赖 PATH 里的 hf 命令）。"""
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
DEST = Path(r"D:\models\llm\qwen4-35b-a3b-bf16")
DEST.mkdir(parents=True, exist_ok=True)
LOG = Path(r"D:\work-jobs\bxs\logs\hf-download.log")

REPO = "Quat3rnion/Qwen4-35B-A3B-BF16-abliterated"

# python -m huggingface_hub.commands.huggingface_cli download ...
# 更可靠：直接用 python API 的后台脚本
worker = Path(r"D:\work-jobs\bxs\unpack\_dl_worker.py")
worker.write_text(f'''import sys
sys.stdout.reconfigure(encoding="utf-8")
from huggingface_hub import snapshot_download

print("start", flush=True)
p = snapshot_download(
    repo_id="{REPO}",
    local_dir=r"{DEST}",
    allow_patterns=["*.json", "*.safetensors", "*.txt", "*.md"],
    max_workers=4,
)
print("done:", p, flush=True)
''', encoding="utf-8")

print("worker:", worker)
print("repo:", REPO)
print("dest:", DEST)

# 后台启动
b64 = __import__("base64").b64encode(
    (f'$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create '
     f'-Arguments @{{ CommandLine = \'{sys.executable} -u "{worker}" > "{LOG}" 2>&1\'; '
     f'CurrentDirectory = \'D:\\work-jobs\\bxs\' }}; '
     f'"rc=$($r.ReturnValue) pid=$($r.ProcessId)"').encode("utf-16-le")).decode()

r = subprocess.run(["ssh", "calc",
                    f"powershell -NoProfile -NonInteractive -EncodedCommand {b64}"],
                   capture_output=True, text=True, encoding="utf-8",
                   errors="replace")
print("\n启动:", (r.stdout or r.stderr).strip()[:150])
