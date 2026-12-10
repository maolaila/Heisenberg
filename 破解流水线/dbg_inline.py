import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
f = Path(r"C:\Heisenberg\破解流水线\re_out\index.2676d.s1.inline.js")
r = subprocess.run(["node", "--check", str(f)], capture_output=True,
                   text=True, encoding="utf-8", errors="replace")
err = r.stderr or ""
print("=== 错误摘要 ===")
for line in err.splitlines():
    if "SyntaxError" in line or "^" in line or "Error" in line:
        print(" ", line.strip()[:160])

print("\n=== 找 SyntaxError 的行列 ===")
import re
m = re.search(r":(\d+)\n(.*)\n(\s*)\^", err)
if m:
    lineno = int(m.group(1))
    print(f"  line {lineno}")
else:
    # node 输出通常是一整行（文件只有 1 行）
    print("  (单行文件)")

# 常见坏模式扫描
src = f.read_text(encoding="utf-8", errors="replace")
print("\n=== 坏模式扫描 ===")
checks = [
    (r'"\s*\+=\s*"', '字符串 += 字符串'),
    (r'\]\s*=\s*"[^"]*"\s*\+=\s*"', 'X]="..."+="..."'),
    (r';;\s*\+\+', '奇怪 ++'),
    (r'\+\s*\+\s*\+', '连续 ++'),
    (r'"\s*\+\+\s*"', '"++"'),
    (r'=\s*;\s*=;', '空等号'),
]
for pat, name in checks:
    hits = re.findall(pat, src)
    if hits:
        print(f"  {name}: {len(hits)}")
        for h in hits[:3]:
            print(f"     {h!r}")

# 找可能的空语句残留
print("\n=== 抽样：折叠后的片段（找 A09 附近）")
i = src.find("N4[99]=2")
if i > 0:
    seg = src[i:i + 700]
    print(seg[:700])
