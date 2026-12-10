import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(__file__).resolve().parent / "target_server.py"
t = p.read_text(encoding="utf-8")

# 在 do_POST 里加 /ping2（body 传命令，最干净的注入点）
if "/ping2" not in t:
    t = t.replace(
        '''        # W17 竞态
        if u.path == "/buy":''',
        '''        # W3 命令注入（POST 版：body 直接当命令）
        if u.path == "/ping2":
            try:
                r = subprocess.run(body.strip(), shell=True, capture_output=True, timeout=8)
                out = (r.stdout or b"").decode("utf-8", "replace") + \\
                      (r.stderr or b"").decode("utf-8", "replace")
            except Exception as e:
                out = f"EXEC_ERR: {e}"
            if any(x in body for x in ("&&", "||", ";", "|", "&")):
                HITS["cmdi"] += 1
            return self._send(200, out)

        # W17 竞态
        if u.path == "/buy":''')
    # 确保 do_POST 里有 import subprocess
    if "import subprocess" not in t.split("def do_POST")[1]:
        t = t.replace('''    def do_POST(self):
        u = urllib.parse.urlsplit(self.path)''',
                      '''    def do_POST(self):
        import subprocess
        u = urllib.parse.urlsplit(self.path)''')
    p.write_text(t, encoding="utf-8")
    print("added /ping2 (POST)")
else:
    print("already")
