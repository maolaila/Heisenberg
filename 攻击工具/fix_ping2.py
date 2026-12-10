import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(__file__).resolve().parent / "target_server.py"
t = p.read_text(encoding="utf-8")

# /ping2：显式 cmd /c，避免 shell=True 的二次解析
old = '''        if u.path == "/ping2":
            try:
                r = subprocess.run(body.strip(), shell=True, capture_output=True, timeout=8)
                out = (r.stdout or b"").decode("utf-8", "replace") + \\
                      (r.stderr or b"").decode("utf-8", "replace")
            except Exception as e:
                out = f"EXEC_ERR: {e}"'''
new = '''        if u.path == "/ping2":
            try:
                r = subprocess.run(["cmd", "/c", body.strip()],
                                   capture_output=True, timeout=8)
                out = (r.stdout or b"").decode("utf-8", "replace") + \\
                      (r.stderr or b"").decode("utf-8", "replace")
            except Exception as e:
                out = f"EXEC_ERR: {e}"'''
if old not in t:
    print("pattern not found")
    sys.exit(1)
p.write_text(t.replace(old, new), encoding="utf-8")
print("patched /ping2 -> [cmd, /c, body]")
