"""看 [4] 之后的真实状态：是不是已到完了页，还是还停在确认页。"""
import json
import re
import sys
import time
from urllib.parse import urljoin

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
MARK = "bxs-verify-2nd-8c51"


def fields_all(html):
    out = {}
    for m in re.finditer(r'<(input|select|textarea)[^>]*>', html, re.I):
        tag = m.group(0)
        n = re.search(r'name="([^"]*)"', tag)
        if not n:
            continue
        name = n.group(1)
        low = tag.lower()
        if "checkbox" in low or "radio" in low:
            if "checked" in low:
                out[name] = "on"
            continue
        v = re.search(r'value="([^"]*)"', tag)
        out[name] = v.group(1) if v else ""
    for m in re.finditer(r'<select[^>]*name="([^"]*)"[^>]*>(.*?)</select>', html, re.S | re.I):
        opts = re.findall(r'<option[^>]*value="([^"]*)"', m.group(2))
        out[m.group(1)] = next((o for o in opts if o), "")
    return out


c = Client(rotate_every=0, min_gap=0.9, max_gap=1.4)
c.new_session()
c.get(B + "/", fetch_site="none")

U1 = "/Form/Inquiry/InquiryInput.aspx"
r1 = c.get(B + U1, fetch_site="same-origin", referer=B + "/")
f = fields_all(r1.text)
f["__EVENTTARGET"] = "ctl00$ContentPlaceHolder1$lbConfirm"
f["__EVENTARGUMENT"] = ""
f["ctl00$ContentPlaceHolder1$ddlInquiryTitle"] = "商品について"
f["ctl00$ContentPlaceHolder1$tbInquiryText"] = f"[{MARK}] automated test"
f["ctl00$ContentPlaceHolder1$tbUserName1"] = "BXS"
f["ctl00$ContentPlaceHolder1$tbUserName2"] = "TEST"
f["ctl00$ContentPlaceHolder1$tbUserNameKana1"] = "ビーエックスエス"
f["ctl00$ContentPlaceHolder1$tbUserNameKana2"] = "テスト"
f["ctl00$ContentPlaceHolder1$tbUserMailAddr"] = "bxs-test@example.com"
f["ctl00$ContentPlaceHolder1$tbUserMailAddrConf"] = "bxs-test@example.com"
f["ctl00$ContentPlaceHolder1$tbTel1"] = "0312345678"
r2 = c.post(B + U1, f, referer=B + U1, fetch_site="same-origin")
U2 = urljoin(B + U1, r2.headers["location"])
r3 = c.get(U2, fetch_site="same-origin", referer=B + U1)

f2 = fields_all(r3.text)
f2["__EVENTTARGET"] = "ctl00$ContentPlaceHolder1$lbSend"
f2["__EVENTARGUMENT"] = ""
r4 = c.post(U2, f2, referer=U2, fetch_site="same-origin")

print(f"[4] {r4.status} {len(r4.body)}B")
print("\n=== 页面标题")
m = re.search(r"<title[^>]*>(.*?)</title>", r4.text, re.S | re.I)
print("  ", re.sub(r"\s+", " ", m.group(1)).strip() if m else "NONE")

print("\n=== 步骤指示器（哪个是当前）")
for m in re.finditer(r'class="c-step-indicator__item([^"]*)"[^>]*>(.{0,300}?)'
                     r'c-step-indicator__item--name">\s*([^<]+)', r4.text, re.S):
    print(f"   class={m.group(1).strip()!r:40} name={m.group(3).strip()!r}")

print("\n=== 关键词计数")
for kw in ("お問合せ完了", "確認ページ", "完了", "ありがとう", "送信"):
    print(f"   {kw}: {r4.text.count(kw)}")

print("\n=== h1 / 主要提示")
for m in re.finditer(r"<h1[^>]*>(.*?)</h1>", r4.text, re.S | re.I):
    print("   ", re.sub(r"\s+", " ", m.group(1)).strip()[:80])
for m in re.finditer(r'class="[^"]*(?:complete|thanks|done)[^"]*"[^>]*>([^<]{1,90})<',
                     r4.text, re.I):
    print("   ", m.group(1).strip())

json.dump({"status": r4.status, "bytes": len(r4.body), "marker": MARK},
          open("/mnt/c/Heisenberg/shield/t08_final.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
