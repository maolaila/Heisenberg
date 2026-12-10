import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(__file__).resolve().parent / "target_server.py"
t = p.read_text(encoding="utf-8")

old = '''        if u.path == "/ping2":
            try:'''
new = '''        if u.path == "/ping2":
            import base64 as _b64
            if self.headers.get("Content-Type", "").startswith("application/x-b64"):
                try:
                    body = _b64.b64decode(body).decode("utf-8", "replace")
                except Exception as e:
                    return self._send(400, f"b64 err: {e}")
            try:'''
if old not in t:
    print("pattern not found"); sys.exit(1)
p.write_text(t.replace(old, new), encoding="utf-8")
print("patched: ping2 accepts base64")
