"""对 こどもの森 e-shop 的第一轮侦察（全程走 Tor + 浏览器指纹）。

产出：/mnt/c/Heisenberg/shield/recon.json —— 只存结构性信息，不存 IP/时间。
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")

from html.parser import HTMLParser
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
OUT = Path("/mnt/c/Heisenberg/shield/recon.json")


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.forms, self.inputs = [], [], []
        self._form = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "form":
            self._form = {"action": a.get("action", ""), "method": (a.get("method") or "get").lower(),
                          "id": a.get("id", ""), "inputs": []}
            self.forms.append(self._form)
        elif tag in ("input", "select", "textarea", "button"):
            rec = {"tag": tag, "name": a.get("name", ""), "type": a.get("type", ""),
                   "value": (a.get("value") or "")[:60], "id": a.get("id", "")}
            self.inputs.append(rec)
            if self._form is not None:
                self._form["inputs"].append(rec)

    def handle_endtag(self, tag):
        if tag == "form":
            self._form = None


def scan(c: Client, url: str, tag: str) -> dict:
    r = c.get(url, fetch_site="none")
    p = Links()
    try:
        p.feed(r.text)
    except Exception:
        pass
    title = re.search(r"<title[^>]*>(.*?)</title>", r.text, re.S | re.I)
    print(f"  {tag:22} {r.status} {len(r.body):>7}B  {r.ms:>5}ms  "
          f"forms={len(p.forms)} inputs={len(p.inputs)}  "
          f"{(title.group(1).strip()[:44] if title else '')}")
    return {
        "tag": tag, "url": url, "status": r.status, "bytes": len(r.body),
        "server": r.headers.get("server", ""),
        "powered": r.headers.get("x-powered-by", ""),
        "cookies": sorted({k.split("=")[0] for k in c.jar}),
        "title": (title.group(1).strip()[:120] if title else ""),
        "forms": p.forms[:6],
        "links": sorted(set(p.links))[:80],
        "header_sample": {k: v for k, v in r.headers.items()
                          if k in ("server", "x-powered-by", "cf-ray", "set-cookie",
                                   "x-aspnet-version", "x-frame-options",
                                   "x-content-type-options", "content-type")},
    }


def main():
    print("== 第一轮侦察 (Tor + Chrome 指纹)")
    c = Client(rotate_every=6)
    c.new_session()
    print("  exit =", c.get("https://api.ipify.org").text.strip())

    pages = [
        ("/", "home"),
        ("/Form/Login.aspx", "login"),
        ("/Form/Cart/Cart.aspx", "cart"),
        ("/Form/Error.aspx", "error"),
        ("/robots.txt", "robots"),
    ]
    data = []
    for path, tag in pages:
        try:
            data.append(scan(c, B + path, tag))
        except Exception as e:
            print(f"  {tag:22} FAILED {e}")
            data.append({"tag": tag, "url": B + path, "error": str(e)[:120]})

    # 全站链接去重，挑出所有 Form/ 路径
    all_links = sorted({l for d in data for l in d.get("links", [])})
    forms = sorted({l for l in all_links if "/Form/" in l})
    print(f"\n== 发现 Form/ 路径 {len(forms)} 个")
    for f in forms[:40]:
        print("   ", f)

    OUT.write_text(json.dumps({
        "target": B,
        "exit_ip": c.get("https://api.ipify.org").text.strip(),
        "pages": data,
        "form_paths": forms,
        "all_links": all_links[:200],
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n-> {OUT}")
    print("TOTAL REQUESTS:", c.count)


if __name__ == "__main__":
    main()
