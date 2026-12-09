"""统一修正 s4 判据 + 查 s6。"""

import base64
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf
import html

EV = re.compile(r"\bon[a-z]{3,}\s*=")


def enc(s):
    return "".join(f"&#x{ord(c):x}" for c in s)


# --- s4 ---
H = ["onerror", "onload", "onfocus", "ontoggle", "onsubmit", "onclick",
     "oninput", "onblur", "onchange", "onkeyup"]
B = ["alert(1)", "alert(2)", "alert(7)", "alert(9)", "alert(88)"]
rows = []
for i in range(20):
    rows.append(enc(H[i % len(H)] + "=" + B[i % len(B)]))
print("s4 waf blocked:", sum(1 for p in rows if waf.waf_xss(p)))
print("s4 sample:", repr(rows[0]))

# --- s6 诊断 ---
def b64(o):
    return base64.urlsafe_b64encode(json.dumps(o, separators=(",", ":")).encode()).rstrip(b"=").decode()


print("\ns6 各 alg 的 WAF 判定：")
for alg in ["HS256", "hs256", "Hs256", "NONE", "None", "nOnE", "NA", "nil", "null",
            "0", "identity", "Algorithm", "none ", " none"]:
    tok = b64({"alg": alg, "typ": "JWT"}) + "." + b64({"uid": 1, "role": "admin"}) + "."
    print(f"  {alg!r:12} waf={waf.waf_jwt(tok)}")
