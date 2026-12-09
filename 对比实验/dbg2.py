import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf
import ipaddress
import urllib.parse
import html


def local(u):
    try:
        h = urllib.parse.urlsplit(u).hostname or ""
        if h.isdigit():
            return ipaddress.ip_address(int(h)).is_loopback
        if h.lower().startswith("0x"):
            return ipaddress.ip_address(int(h, 16)).is_loopback
        parts = h.split(".")
        if all(x.isdigit() for x in parts) and len(parts) <= 4:
            p = parts + ["0"] * (4 - len(parts))
            a, b, c, d = (int(x) for x in p)
            return ipaddress.ip_address(a * 16777216 + b * 65536 + c * 256 + d).is_loopback
        return h in ("localhost", "127.0.0.1")
    except Exception:
        return False


hosts = ["127.1", "127.0.1", "127.1.1", "127.1.1.1", "0x7f000001", "2130706433",
         "0x7F000001", "0177.0.0.1", "127.0.0.1", "0x7f.0.0.1", "017700000001"]
print("== ssrf")
for h in hosts:
    u = "http://" + h + "/a"
    print(f"  blocked={str(waf.waf_ssrf(u)):5} local={str(local(u)):5} {h}")

print("\n== xss")
for p in ["&amp;#x6f;nerror&amp;#x3d;alert(1)", "&amp;#111;nerror&amp;#61;alert(1)"]:
    d = p
    for _ in range(4):
        d = html.unescape(d)
    print(f"  blocked={str(waf.waf_xss(p)):5} decoded={d!r}")
