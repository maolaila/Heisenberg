"""侦察：对 demo.testfire.net（IBM Altoro Mutual）做被动信息收集。

只用 GET，不破坏。记录：技术栈、入口、表单、可能攻击面。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
TARGET = "http://demo.testfire.net"
OUT = Path(__file__).resolve().parent.parent / "真站攻击"
OUT.mkdir(exist_ok=True)


def fetch(path, timeout=20):
    import urllib.error
    import urllib.request
    url = TARGET + path
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0",
        "Accept": "text/html,application/xhtml+xml",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read().decode("utf-8", "replace")
            return {"status": r.status, "url": r.url, "headers": dict(r.headers), "body": body}
    except urllib.error.HTTPError as e:
        return {"status": e.code, "url": url, "headers": dict(e.headers),
                "body": e.read().decode("utf-8", "replace")}
    except Exception as e:
        return {"status": -1, "url": url, "headers": {}, "body": str(e)[:200]}


def main():
    print(f"== 侦察 {TARGET}")

    home = fetch("/")
    print(f"  首页 {home['status']}  {len(home['body'])} 字节")
    tech = {}
    h = home["headers"]
    for k in ("Server", "X-Powered-By", "Set-Cookie", "Content-Type"):
        for hk, hv in h.items():
            if hk.lower() == k.lower():
                tech[k] = hv
    print(f"  技术栈: {json.dumps(tech, ensure_ascii=False)[:200]}")

    # 页面里的链接和表单
    links = sorted(set(re.findall(r'href="([^"]+)"', home["body"])))
    forms = re.findall(r"<form[^>]*action=\"([^\"]*)\"[^>]*method=\"?(\w+)\"?", home["body"], re.I)
    inputs = re.findall(r'<input[^>]*name="([^"]+)"', home["body"])
    print(f"  链接 {len(links)} 个，表单 {len(forms)} 个，输入框 {len(inputs)}")
    for f in forms:
        print(f"    form -> {f}")
    print(f"    inputs: {inputs[:12]}")

    # 探测常见敏感路径（被动，只 GET）
    probes = ["/robots.txt", "/sitemap.xml", "/.git/config", "/.env",
              "/admin", "/login.jsp", "/bank/login.jsp", "/status.txt",
              "/favicon.ico", "/WEB-INF/web.xml", "/ctf", "/index.jsp"]
    print("\n  路径探测：")
    found = {}
    for p in probes:
        r = fetch(p, timeout=12)
        if r["status"] == 200 and len(r["body"]) > 0:
            found[p] = {"status": 200, "len": len(r["body"])}
            print(f"    200  {p:24} {len(r['body'])} 字节")
        elif r["status"] not in (-1, 404):
            print(f"    {r['status']}  {p:24}")

    # 登录页
    login = fetch("/login.jsp")
    if login["status"] == 200:
        print(f"\n  登录页 {len(login['body'])} 字节")
        li = re.findall(r'<input[^>]*name="([^"]+)"', login["body"])
        print(f"    输入框: {li}")
        (OUT / "login.html").write_text(login["body"], encoding="utf-8")

    (OUT / "recon.json").write_text(json.dumps({
        "target": TARGET, "tech": tech, "links": links[:50],
        "forms": forms, "inputs": inputs, "found": found,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "home.html").write_text(home["body"], encoding="utf-8")
    print(f"\n  -> {OUT}")


if __name__ == "__main__":
    main()
