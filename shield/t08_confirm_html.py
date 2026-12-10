import re
import sys
import time
from urllib.parse import urljoin

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
JAR = {}


def nc():
    c = Client(rotate_every=0, min_gap=0.8, max_gap=1.2, timeout=60)
    c.jar = dict(JAR)
    return c


def sync(c):
    JAR.clear()
    JAR.update(c.jar)


def fields_all(html):
    out = {}
    for m in re.finditer(r'<(input|select|textarea)[^>]*>', html, re.I):
        tag = m.group(0)
        n = re.search(r'name="([^"]*)"', tag)
        if not n:
            continue
        v = re.search(r'value="([^"]*)"', tag)
        out[n.group(1)] = v.group(1) if v else ""
    return out


c = nc()
c.get(B + "/", fetch_site="none")
r1 = c.get(B + "/Form/Inquiry/InquiryInput.aspx", fetch_site="same-origin", referer=B + "/")
sync(c)
f = fields_all(r1.text)
f["__EVENTTARGET"] = "ctl00$ContentPlaceHolder1$lbConfirm"
f.update({"ctl00$ContentPlaceHolder1$ddlInquiryTitle": "商品について",
          "ctl00$ContentPlaceHolder1$tbInquiryText": "[bxs-probe] test",
          "ctl00$ContentPlaceHolder1$tbUserName1": "BXS",
          "ctl00$ContentPlaceHolder1$tbUserName2": "T",
          "ctl00$ContentPlaceHolder1$tbUserNameKana1": "ビー",
          "ctl00$ContentPlaceHolder1$tbUserNameKana2": "テ",
          "ctl00$ContentPlaceHolder1$tbUserMailAddr": "bxs-test@example.com",
          "ctl00$ContentPlaceHolder1$tbUserMailAddrConf": "bxs-test@example.com",
          "ctl00$ContentPlaceHolder1$tbTel1": "0312345678"})
r2 = c.post(B + "/Form/Inquiry/InquiryInput.aspx", f,
            referer=B + "/Form/Inquiry/InquiryInput.aspx")
sync(c)
U2 = urljoin(B, r2.headers["location"])

c2 = nc()
r3 = c2.get(U2, fetch_site="same-origin")
sync(c2)
print(f"confirm: {r3.status} {len(r3.body)}B")

print("\n=== lbSend 原始 HTML ===")
i = r3.text.find("lbSend")
print(r3.text[max(0, i - 400):i + 300].replace("\n", " "))

print("\n=== 确认页所有 linkbutton (WebForm_PostBackOptions) ===")
for m in re.finditer(r'WebForm_PostBackOptions\(&quot;([^&]+)&quot;,', r3.text):
    print("  ", m.group(1))

print("\n=== 确认页 hidden 字段 ===")
for k, v in fields_all(r3.text).items():
    print(f"  {k}: len={len(v)}")

print("\n=== 确认页所有 <a> 的 href ===")
for m in re.finditer(r'<a[^>]*href="(javascript[^"]{0,120})"[^>]*>', r3.text):
    print("  ", m.group(1)[:120])
