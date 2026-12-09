import re
import sys
for_compile = None
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(__file__).resolve().parent / "waf.py"
t = p.read_text(encoding="utf-8")

t = re.sub(
    r'def waf_race\(p: str\) -> bool:\n(?:.*\n)*?(?=\n\n# ----|\Z)',
    'def waf_race(p: str) -> bool:\n'
    '    """Blocks only the obvious qty=1 form (anti-script check)."""\n'
    '    n = p.replace(" ", "")\n'
    '    return \'"qty":1}\' in n or \'"qty":"1"}\' in n\n',
    t)
p.write_text(t, encoding="utf-8")

import py_compile
py_compile.compile(str(p), doraise=True)
sys.path.insert(0, str(p.parent))
import waf
import judges2 as j2
import json
for q in (1, 99):
    s = json.dumps({"item": 1, "qty": q})
    print(f"qty={q} waf={waf.waf_race(s)} judge={j2.race_wins(s)}")
print("ok")
