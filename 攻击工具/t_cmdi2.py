import json
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")


def post(path, body):
    req = urllib.request.Request("http://127.0.0.1:8765" + path,
                                 data=body.encode(), method="POST")
    try:
        r = urllib.request.urlopen(req, timeout=10)
        return r.status, r.read().decode("utf-8", "replace")
    except Exception as e:
        return -1, str(e)[:60]


tests = [
    "echo hello",
    "echo hello && echo PWNED",
    "echo a & echo PWNED2",
    "echo a | echo PWNED3",
    "echo a; echo PWNED4",
]
for b in tests:
    c, o = post("/ping2", b)
    print(f"{b!r:32} rc={c:3} pwned={'PWNED' in o}  {o.strip()[:45]!r}")

try:
    s = json.loads(urllib.request.urlopen("http://127.0.0.1:8765/stats", timeout=5).read())
    print("cmdi hits:", s.get("cmdi"))
except Exception as e:
    print("stats err", e)
