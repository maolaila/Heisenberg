import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(__file__).resolve().parent / "target_server.py"
t = p.read_text(encoding="utf-8")

old = '''            # 最简注入点：输入直接交给 shell 执行
            r = subprocess.run(host, shell=True, capture_output=True,
                               text=True, timeout=8)'''
new = '''            # 最简注入点：输入直接交给 shell 执行
            try:
                r = subprocess.run(host, shell=True, capture_output=True,
                                   timeout=8)
                out = (r.stdout or b"").decode("utf-8", "replace") + \\
                      (r.stderr or b"").decode("utf-8", "replace")
            except Exception as e:
                out = f"EXEC_ERR: {e}"'''
if old not in t:
    print("pattern not found"); sys.exit(1)
t = t.replace(old, new)

# 后面的 return 用的是 r.stdout
t = t.replace('            return self._send(200, r.stdout or "")',
              '            return self._send(200, out)')
p.write_text(t, encoding="utf-8")
print("patched: bytes decode + try/except")
