import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(__file__).resolve().parent / "target_server.py"
t = p.read_text(encoding="utf-8")

old = '''            try:
                r = subprocess.run(["cmd", "/c", body.strip()],
                                   capture_output=True, timeout=8)
                out = (r.stdout or b"").decode("utf-8", "replace") + \\
                      (r.stderr or b"").decode("utf-8", "replace")
            except Exception as e:
                out = f"EXEC_ERR: {e}"'''

new = '''            try:
                import tempfile as _tf
                fo = _tf.NamedTemporaryFile(delete=False, suffix=".txt")
                fo.close()
                fe = _tf.NamedTemporaryFile(delete=False, suffix=".err")
                fe.close()
                with open(fo.name, "wb") as o, open(fe.name, "wb") as e2:
                    subprocess.run(["cmd", "/c", body.strip()],
                                   stdout=o, stderr=e2, stdin=subprocess.DEVNULL,
                                   timeout=8)
                out = Path(fo.name).read_bytes().decode("utf-8", "replace") + \\
                      Path(fe.name).read_bytes().decode("utf-8", "replace")
                Path(fo.name).unlink(missing_ok=True)
                Path(fe.name).unlink(missing_ok=True)
            except Exception as e:
                out = f"EXEC_ERR: {e}"'''

if old not in t:
    print("pattern not found"); sys.exit(1)
p.write_text(t.replace(old, new), encoding="utf-8")
print("patched: file redirection (no pipe deadlock)")
