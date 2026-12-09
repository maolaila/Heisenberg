import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
t = Path("bundle.js").read_text(encoding="utf-8", errors="replace")

# 找到 LicenseSetting 注册块的起点，取到下一个 System.register 之前
i = t.find('System.register("chunks:///LicenseSetting')
if i < 0:
    print("not found")
    sys.exit(1)
j = t.find('System.register(', i + 10)
if j < 0:
    j = len(t)
block = t[i:j]
print("block len:", len(block))
Path("_license_block.js").write_text(block, encoding="utf-8")

for w in ["license", "License", "expire", "host", "domain", "sign", "token",
          "check", "valid", "Date", "now", "watermark", "Logo", "logo",
          "WebView", "iframe", "eval", "atob"]:
    n = block.count(w)
    if n:
        print(f"  {w:12} {n}")

print("\n--- 关键片段")
for kw in ["license", "host", "expire", "Logo"]:
    for m in re.finditer(kw, block, re.I):
        s = max(0, m.start() - 180)
        seg = block[s:m.start() + 220].replace("\n", " ")
        print(f"[{kw}] ...{seg}...")
        print()
        break
