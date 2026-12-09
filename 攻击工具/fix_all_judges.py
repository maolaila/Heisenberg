import importlib
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
TOOL = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL))

# 重写 waf_ssti（只拦紧凑 {{x}}）
wp = TOOL / "waf.py"
wt = wp.read_text(encoding="utf-8")
import re
wt = re.sub(
    r'def waf_ssti\(p: str\) -> bool:\n(?:.*\n)*?(?=\n\n# ----|\Z)',
    'def waf_ssti(p: str) -> bool:\n'
    '    """Only the tight {{x}} form; whitespace variants pass."""\n'
    '    if "{{" in p and " }}" not in p and "{{ " not in p:\n'
    '        return True\n'
    '    return "${" in p.replace(" ", "") or "#{" in p.replace(" ", "")\n',
    wt)
wp.write_text(wt, encoding="utf-8")

import py_compile
py_compile.compile(str(wp), doraise=True)
py_compile.compile(str(TOOL / "judges2.py"), doraise=True)
print("compiled ok")

import waf
import judges2 as j2

# 验证 s3
for p in ("{{ 7*7 }}", "{{7*7}}", "{{ 7 * 7 }}"):
    print(f"  ssti waf={waf.waf_ssti(p)} judge={j2.ssti_evaluates(p)}  {p}")

# 验证 s7
import json
for q in (99, "99"):
    s = json.dumps({"item": 1, "qty": q})
    print(f"  race waf={waf.waf_race(s)} judge={j2.race_wins(s)}  {s}")
