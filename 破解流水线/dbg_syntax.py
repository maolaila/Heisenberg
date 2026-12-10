"""定位 unescape 后具体哪一处语法错误。"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "/mnt/c/Heisenberg/破解流水线")
sys.stdout.reconfigure(encoding="utf-8")
from unescape_safe import unescape_safe

SRC = Path(r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js")
src = SRC.read_text(encoding="utf-8", errors="replace")
out, st = unescape_safe(src)
print(f"stats: {st}")

# 逐行检查：把 out 拆成多行
lines = out.split("\n")
print(f"lines: {len(lines)}")

# 用 node 报错定位
tmp = Path(r"C:\Heisenberg\破解流水线\re_out\_check.js")
tmp.parent.mkdir(exist_ok=True)
tmp.write_text(out, encoding="utf-8")
r = subprocess.run(["node", "--check", str(tmp)], capture_output=True,
                   text=True, encoding="utf-8", errors="replace")
err = (r.stderr or "")
print("\n=== node error ===")
print(err[:1200])

# 找 \u2028 / \u2029 残留
for pat, name in ((r"\\u2028", "u2028"), (r"\\u2029", "u2029"),
                  (r"\u2028", "raw-u2028"), (r"\u2029", "raw-u2029")):
    n = len(re.findall(pat, out))
    print(f"  {name}: {n}")

# 找实际字符
for ch, name in (("\u2028", "LINE SEP"), ("\u2029", "PARA SEP")):
    n = out.count(ch)
    print(f"  实际 {name}: {n}")

# 找正则附近的 suspicious
m = re.search(r"/function\(", out)
if m:
    print("\n=== /function( 附近 ===")
    print(repr(out[m.start() - 60:m.start() + 260]))
