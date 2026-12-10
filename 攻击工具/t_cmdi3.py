import base64
import json
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")


def post(path, body, ctype="text/plain"):
    req = urllib.request.Request("http://127.0.0.1:8765" + path,
                                 data=body.encode("utf-8"),
                                 headers={"Content-Type": ctype},
                                 method="POST")
    try:
        r = urllib.request.urlopen(req, timeout=10)
        return r.status, r.read().decode("utf-8", "replace")
    except Exception as e:
        return -1, str(e)[:60]


# 1) 直接发（对照组）
print("== raw body")
for b in ["echo hello", "echo a && echo PWNED"]:
    c, o = post("/ping2", b)
    print(f"  {b!r:30} rc={c:3} {o.strip()[:40]!r}")

# 2) base64 传（绕过 HTTP body 的字符问题）
print("\n== base64 body")
for b in ["echo hello", "echo a && echo PWNED", "echo a & echo PWNED2"]:
    enc = base64.b64encode(b.encode()).decode()
    c, o = post("/ping2", enc, "application/x-b64")
    print(f"  {b!r:30} rc={c:3} {o.strip()[:40]!r}")
