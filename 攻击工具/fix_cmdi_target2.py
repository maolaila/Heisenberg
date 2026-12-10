import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(__file__).resolve().parent / "target_server.py"
t = p.read_text(encoding="utf-8")

old = '''            r = subprocess.run(f"ping -n 1 {host}", shell=True, capture_output=True,
                               text=True, timeout=5)'''
new = '''            # 真注入点：直接交给 cmd 执行（最经典、最容易注入的形态）
            r = subprocess.run(f"cmd /c echo %COMPUTERNAME% & {host}",
                               shell=True, capture_output=True,
                               text=True, timeout=8)'''
if old not in t:
    print("pattern not found")
    sys.exit(1)
p.write_text(t.replace(old, new), encoding="utf-8")
print("patched: /ping uses cmd /c")
