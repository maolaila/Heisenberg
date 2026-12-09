import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
t = open("bundle.js", encoding="utf-8", errors="replace").read()

mods = re.findall(r'System\.register\("([^"]+)"', t)
print("modules:", len(mods))
for m in mods:
    print("  ", m)

print()
print("--- 所有像模块名的字符串（含 assets 路径）")
cands = sorted(set(re.findall(r'"([A-Za-z][A-Za-z0-9_\-/]{2,40}\.js)"', t)))
print(len(cands))
for c in cands[:60]:
    print("  ", c)
