import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import importlib
import waf
importlib.reload(waf)
import html
import re
from urllib.parse import unquote_plus

p = "&#x6f;nerror&#x3d;alert(1)"
n = html.unescape(unquote_plus(p))
n = re.sub(r"\s+", "", n).lower()
print("normalized:", repr(n))
for t in waf.XSS_TOKENS:
    if t in n:
        print("  hit token:", repr(t))
print("has < or >:", "<" in n or ">" in n)
print("blocked:", waf.waf_xss(p))
