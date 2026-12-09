import re
import sys
sys.stdout.reconfigure(encoding="utf-8")

t = open("application.39209.js", encoding="utf-8", errors="replace").read()

pats = {
    "urls": r"https?://[a-zA-Z0-9.\-]+[^\s\"'`]{0,80}",
    "asset_paths": r"['\"](?:assets|resources|bundle)[^'\"]{0,90}['\"]",
    "json_files": r"[a-zA-Z0-9_\-/]+\.json",
    "config_keys": r"(?:settings|config|bundle)[A-Za-z]*\s*[:=]",
}
for name, p in pats.items():
    seen = []
    for m in re.findall(p, t):
        if m not in seen:
            seen.append(m)
    print(f"--- {name}: {len(seen)}")
    for s in seen[:20]:
        print("   ", s[:120])
