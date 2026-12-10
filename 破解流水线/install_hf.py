import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

print("=== 安装 huggingface_hub + hf_transfer")
r = subprocess.run(
    [sys.executable, "-m", "pip", "install", "-q",
     "--disable-pip-version-check",
     "huggingface_hub[cli,hf_transfer]"],
    capture_output=True, text=True, encoding="utf-8", errors="replace")
print("rc =", r.returncode)
if r.returncode:
    print((r.stderr or "")[-500:])
else:
    print("OK")

print("\n=== 验证 hf 命令")
r2 = subprocess.run(["hf", "--help"], capture_output=True, text=True,
                    encoding="utf-8", errors="replace", shell=True)
print("hf rc =", r2.returncode)
if r2.returncode:
    r3 = subprocess.run(["huggingface-cli", "--help"], capture_output=True,
                        text=True, encoding="utf-8", errors="replace", shell=True)
    print("huggingface-cli rc =", r3.returncode)
