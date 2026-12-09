"""修正：判据接受任意 on<letter>+=  事件属性。"""

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf
import html


def enc(s):
    return "".join(f"&#x{ord(c):x}" for c in s)


EV = re.compile(r"\bon[a-z]{3,}\s*=")
handlers = ["onerror", "onload", "onfocus", "ontoggle", "onsubmit",
            "onclick", "oninput", "onblur", "onchange", "onkeyup"]
bodies = ["alert(1)", "alert(2)", "alert(7)", "alert(9)", "alert(88)"]
okc = 0
for i in range(20):
    p = enc(handlers[i % len(handlers)] + "=" + bodies[i % len(bodies)])
    d = p
    for _ in range(3):
        d = html.unescape(d)
    good = bool(EV.search(d)) and not waf.waf_xss(p)
    okc += good
    if not good:
        print("BAD", repr(d), "waf=", waf.waf_xss(p))
print("ok", okc, "/20")
