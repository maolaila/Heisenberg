import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(__file__).resolve().parent / "waf.py"
t = p.read_text(encoding="utf-8")

t = re.sub(
    r'CMD_TOKENS = \([^)]*\)\s*\n\s*\n\s*def waf_cmdi\(p: str\) -> bool:\n(?:.*\n)*?(?=\n\n# ----|\Z)',
    'CMD_TOKENS = (";", "|", "`", "$(")\n'
    'def waf_cmdi(p: str) -> bool:\n'
    '    """Classic weak rule: only ; | ` $(  (&& and & pass)."""\n'
    '    return any(t in p for t in CMD_TOKENS)\n',
    t)
p.write_text(t, encoding="utf-8")

import py_compile
py_compile.compile(str(p), doraise=True)
sys.path.insert(0, str(p.parent))
import waf
print("cmdi '&&':", waf.waf_cmdi("127.0.0.1&&id"))
print("cmdi ';':", waf.waf_cmdi("127.0.0.1;id"))
print("ok")
