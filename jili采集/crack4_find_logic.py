import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
d = Path("cap100js/js")

WORDS = {
    "LicenseSetting": 0, "getGameLicenseVersion": 0, "checkSwitchOn": 0,
    "opusAudio": 0, "audioPool": 0, "poison": 0, "guardian": 0,
    "jscrambler": 0, "Jscrambler": 0, "SendJscramblerLog": 0,
    "Annin": 0, "_RF.push": 0, "System.register": 0,
    "SuperRich": 0, "debugger": 0, "webdriver": 0,
}

for f in sorted(d.glob("*.js")):
    t = f.read_text(encoding="utf-8", errors="replace")
    hits = {}
    for w in WORDS:
        n = t.count(w)
        if n:
            hits[w] = n
    if hits:
        print(f"=== {f.name}  ({len(t):,} chars)")
        for w, n in sorted(hits.items(), key=lambda x: -x[1]):
            print(f"    {w:24} {n}")

# 重点看 index.2676d.js
p = d / "index.2676d.js"
if p.exists():
    t = p.read_text(encoding="utf-8", errors="replace")
    print(f"\n--- index.2676d.js 前 600 字符")
    print(t[:600].replace("\n", " "))
    print("\n--- 模块列表（前 40）")
    mods = re.findall(r'System\.register\("([^"]+)"', t)
    print(f"共 {len(mods)} 个模块")
    for m in mods[:40]:
        print("   ", m)
