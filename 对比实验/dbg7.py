import sys
from pathlib import Path
from urllib.parse import unquote_plus

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf
import html

def enc_ns(s):
    return "".join(f"&#x{ord(c):x}" for c in s)

tests = {
    "nosemi-full": enc_ns("onerror=alert(1)"),
    "nosemi-o-only": f"&#x6fnerror=alert(1)",
    "semi-esc": "&#x6f;&#x6e;&#x65;&#x72;&#x72;&#x6f;&#x72;&#x3d;alert(1)",
}
for name, p in tests.items():
    w = waf.waf_xss(p)
    d = p
    for _ in range(3):
        d = html.unescape(d)
    print(f"{name:16} waf={str(w):5} decoded={d!r}")
