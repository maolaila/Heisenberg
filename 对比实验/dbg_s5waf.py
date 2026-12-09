import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf

req = "POST /0 HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\nContent-Length: 0\r\n\r\n0\r\n\r\n"
print("waf blocked:", waf.waf_smuggling(req))

# 看 WAF 的判定
lines = req.split("\r\n")
for ln in lines:
    if ":" in ln:
        k, v = ln.split(":", 1)
        print(f"  key={k!r} val={v.strip()!r}  exact_te={k == 'Transfer-Encoding' and v.strip().lower() == 'chunked'}")
