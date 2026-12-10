"""深挖：登录表单字段、购物车操作、询价表单字段、登录接口。"""
import json
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urlencode

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"


class Forms(HTMLParser):
    def __init__(self):
        super().__init__()
        self.forms, self._cur = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self._cur = {"action": a.get("action", ""),
                         "method": (a.get("method") or "get").lower(),
                         "id": a.get("id", ""), "fields": []}
            self.forms.append(self._cur)
        elif tag in ("input", "select", "textarea") and self._cur is not None:
            if a.get("name"):
                self._cur["fields"].append({
                    "tag": tag, "name": a["name"],
                    "type": a.get("type", "text"),
                    "value": (a.get("value") or "")[:70],
                })

    def handle_endtag(self, tag):
        if tag == "form":
            self._cur = None


def show_forms(html: str, label: str) -> list[dict]:
    p = Forms()
    p.feed(html)
    print(f"\n### {label}: {len(p.forms)} 个表单")
    for i, f in enumerate(p.forms):
        print(f"  [{i}] {f['method'].upper()} {f['action']} id={f['id']}")
        for fl in f["fields"]:
            vt = f" value={fl['value']!r}" if fl["value"] else ""
            print(f"       - {fl['tag']:7} {fl['type']:10} {fl['name']}{vt}")
    return p.forms


c = Client(rotate_every=7, min_gap=0.6, max_gap=1.2)
c.new_session()
c.get(B + "/", fetch_site="none")

# ---------------- 登录页
r = c.get(B + "/Form/Login.aspx", fetch_site="same-origin", referer=B + "/")
login_forms = show_forms(r.text, "Login.aspx")

# ---------------- 购物车
r2 = c.get(B + "/Form/Order/CartList.aspx", fetch_site="same-origin", referer=B + "/")
cart_forms = show_forms(r2.text, "CartList.aspx")

# ---------------- 询价
r3 = c.get(B + "/Form/Inquiry/InquiryInput.aspx", fetch_site="same-origin", referer=B + "/")
inq_forms = show_forms(r3.text, "InquiryInput.aspx")

# ---------------- 看登录页的 JS 提交逻辑
print("\n### Login.aspx 里的 ajax / 提交目标")
for m in re.finditer(r"(url\s*:\s*['\"]([^'\"]+)|action\s*=\s*['\"]([^'\"]+)['\"]|"
                     r"location\.href\s*=\s*['\"]([^'\"]+))", r.text):
    v = m.group(2) or m.group(3) or m.group(4)
    if v:
        print("   ", v[:90])

print("\n### Login.aspx 里的 form 相关 id/name（含隐藏域）")
for m in re.finditer(r'name="([^"]*)"', r.text):
    n = m.group(1)
    if any(k in n.lower() for k in ("login", "pass", "mail", "user", "id", "auth", "next", "url")):
        print("   ", n)

print("\n### 购物车页里的增减/删除链接")
for m in re.finditer(r'href="([^"]*(?:cart|Cart|CART)[^"]*)"', r2.text):
    print("   ", m.group(1)[:110])

json.dump({"login": login_forms, "cart": cart_forms, "inquiry": inq_forms},
          open("/mnt/c/Heisenberg/shield/forms.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print(f"\n共 {c.count} 请求 -> shield/forms.json")
