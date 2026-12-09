import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path("probe_lvlc/app.js")
if not p.exists():
    print("no app.js")
    sys.exit(1)
t = p.read_text(encoding="utf-8", errors="replace")
print("len", len(t))
pats = [
    r"settingsPath[^,]{0,80}",
    r"[A-Za-z0-9_/.\-]*settings[A-Za-z0-9_/.\-]*",
    r"scriptPackages[^\]]{0,160}",
    r"bundleVers[^}]{0,200}",
    r"assets/[A-Za-z0-9_./\-]+",
]
for ptn in pats:
    hits = sorted(set(re.findall(ptn, t)))
    print(f"--- {ptn}")
    for h in hits[:8]:
        print("   ", h[:160])
