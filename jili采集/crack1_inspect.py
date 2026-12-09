import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
d = Path("pkg100")

s = json.loads((d / "settings.json").read_text(encoding="utf-8"))
print("engine:", s.get("CocosEngine"))
print("scriptPackages:", (s.get("scripting") or {}).get("scriptPackages"))
print("launch:", s.get("launch"))

b = (d / "bundle.js").read_text(encoding="utf-8", errors="replace")
print(f"\nbundle: {len(b)} chars")
print("modules:", re.findall(r'System\.register\("([^"]+)"', b))

WORDS = ["jscrambler", "Jscrambler", "getGameLicenseVersion", "checkSwitchOn",
         "LicenseSetting", "opusAudio", "audioPool", "poison", "guardian",
         "debugger", "webdriver", "eval(", "atob", "_RF.push"]
print("\n关键词：")
for w in WORDS:
    n = b.count(w)
    if n:
        print(f"  {w:24} {n}")

rf = re.findall(r'_RF\.push\(\{\},"([^"]*)","([^"]+)"', b)
print(f"\n_RF 条目 {len(rf)}:")
for uuid, name in rf:
    print(f"   {name}")

cfg = json.loads((d / "config_game.json").read_text(encoding="utf-8"))
print(f"\ngame config: {len(cfg.get('uuids') or [])} uuids")
print("  packs:", list((cfg.get("packs") or {}).keys()))
print("  paths sample:")
for k, v in list((cfg.get("paths") or {}).items())[:8]:
    print(f"    {k}: {v}")
