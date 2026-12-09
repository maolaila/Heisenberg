import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
for f in sorted(Path("pkg709").glob("config.*.json")):
    d = json.loads(f.read_text(encoding="utf-8"))
    name = d.get("name")
    print(f"--- {f.name}  name={name}")
    print("   packs:", list((d.get("packs") or {}).keys()))
    print("   uuids:", len(d.get("uuids") or []))
    print("   paths:", list((d.get("paths") or {}).items())[:4])
    print("   importBase:", d.get("importBase"))
