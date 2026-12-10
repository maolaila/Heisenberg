"""补齐 W3 命令注入：解决 Windows 下 echo 吞分隔符的问题。

根因：靶场把输入拼进 `echo {host}`，Windows cmd 的 `echo` 会把 `&&` 当普通字符。
修法：靶场改成真正的命令位置（`ping {host}` 或 `cmd /c {host}`）。
"""

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(__file__).resolve().parent / "target_server.py"
t = p.read_text(encoding="utf-8")

old = '''        if path == "/ping":
            host = q.get("host", "127.0.0.1")
            import subprocess
            r = subprocess.run(f"echo {host}", shell=True, capture_output=True,
                               text=True, timeout=3)'''

new = '''        if path == "/ping":
            host = q.get("host", "127.0.0.1")
            import subprocess
            # 真命令位置：host 直接拼进 ping（经典命令注入点）
            r = subprocess.run(f"ping -n 1 {host}", shell=True, capture_output=True,
                               text=True, timeout=5)'''

if old not in t:
    print("pattern not found")
    sys.exit(1)
p.write_text(t.replace(old, new), encoding="utf-8")
print("target_server: /ping now uses real ping (injectable)")
