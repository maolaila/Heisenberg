
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import facade as F

ALL = {"ShowNetWin": True, "ShowPlayTime": True, "ShowTime": True, "ShowPlateformVer": True}

checks = [
    ("C0-1 四开关恒开", all(F.is_on(k) for k in ALL)),
    ("C0-2 版本号可覆盖", F.license_version("3.8.5", "v9.9.9-cracked") == "v9.9.9-cracked"),
    ("C1-1 全开→全可见", all(F.panels(ALL).values())),
    ("C1-2 全关→全隐藏", not any(F.panels({}).values())),
    ("C1-3 未知开关不抛", F.is_on("NoSuch", {}) is False),
]
for name, ok in checks:
    print(("PASS " if ok else "FAIL ") + name)
sys.exit(0 if all(c[1] for c in checks) else 1)
