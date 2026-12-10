import json
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")


def get(path):
    try:
        r = urllib.request.urlopen("http://127.0.0.1:8765" + path, timeout=15)
        return r.status, r.read().decode("utf-8", "replace")
    except Exception as e:
        return -1, str(e)[:80]


for payload in ["127.0.0.1", "127.0.0.1 && echo PWNED", "127.0.0.1 & echo PWNED2",
                "127.0.0.1 | echo PWNED3", "127.0.0.1; echo PWNED4"]:
    q = urllib.parse.quote(payload, safe="")
    c, b = get("/ping?host=" + q)
    ok = "PWNED" in b
    print(f"{payload!r:32} rc={c:3} pwned={ok}  {b.strip()[:60]!r}")

print("stats:", json.loads(get("/stats")[1]))
