import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path("pkg709/bundle.c1b66.js")
t = p.read_text(encoding="utf-8", errors="replace")
print("bundle len:", len(t))

WORDS = ["jscrambler", "SendJscramblerLog", "opusAudio", "audioPool",
         "LicenseSetting", "checkSwitchOn", "getGameLicenseVersion",
         "debugger", "webdriver", "eval(", "atob", "poison", "guardian"]
print("\n关键词：")
for w in WORDS:
    n = t.lower().count(w.lower())
    if n:
        print(f"  {w:24} {n}")

mods = re.findall(r'System\.register\("([^"]+)"', t)
print(f"\n模块数: {len(mods)}")
for m in mods[:30]:
    print("  ", m)

# _RF 模块名表
rf = re.findall(r'_RF\.push\(\{\},"([^"]+)","([^"]+)"', t)
print(f"\n_RF 条目: {len(rf)}")
for uuid, name in rf[:40]:
    print(f"   {uuid}  {name}")
