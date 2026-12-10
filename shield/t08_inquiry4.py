"""确认 lbSend 的正确发法：确认页有独立 viewstate，直接 POST 到 Confirm.aspx。"""
import json
import re
import sys
import time
from urllib.parse import urljoin

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
MARK = "bxs-final-9d27"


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
                v = re.search(r'value="([^"]*)"', tag)
                out[name] = v.group(1) if v else "on"
            continue
        v = re.search(r'value="([^"]*)"', tag)
        out[name] = v.group(1) if v else ""
    for m in re.finditer(r'<select[^>]*name="([^"]*)"[^>]*>(.*?)</select>', html, re.S | re.I):
        opts = re.findall(r'<option[^>]*value="([^"]*)"', m.group(2))
        out[m.group(1)] = next((o for o in opts if o), "")
    for m in re.finditer(r'<textarea[^>]*name="([^"]*)"[^>]*>(.*?)</textarea>',
                         html, re.S | re.I):
        out[m.group(1)] = m.group(2).strip()
    return out


c = Client(rotate_every=0, min_gap=0.9, max_gap=1.5, timeout=45)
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

time.sleep(1.5)
r2 = c.post(B + U1, f, referer=B + U1, fetch_site="same-origin")
U2 = urljoin(B + U1, r2.headers["location"])
print(f"[1] {r2.status} -> {U2}")

time.sleep(1.5)
r3 = c.get(U2, fetch_site="same-origin", referer=B + U1)
print(f"[2] 确认页 {r3.status} {len(r3.body)}B marker={MARK in r3.text}")
print(f"    Confirm.aspx 自己的 viewstate 长度: "
      f"{len(re.search(r'name=.{0,3}__VIEWSTATE.{0,3}[^>]*value=.([^\"]*).', r3.text).group(1)) if '__VIEWSTATE' in r3.text else 0}")

f2 = fields_all(r3.text)
f2["__EVENTTARGET"] = "ctl00$ContentPlaceHolder1$lbSend"
f2["__EVENTARGUMENT"] = ""

# 关键：POST 到 Confirm.aspx（不是 Input.aspx）
U_POST = B + U2
time.sleep(1.8)
r4 = c.post(U_POST, f2, referer=U_POST, fetch_site="same-origin")
print(f"[3] POST lbSend -> {r4.status} loc={r4.headers.get('location')!r} {len(r4.body)}B")

done = False
if r4.status == 302:
    U3 = urljoin(U_POST, r4.headers["location"])
    time.sleep(1.5)
    r5 = c.get(U3, fetch_site="same-origin", referer=U_POST)
    print(f"[4] 完了页 {r5.status} {len(r5.body)}B {U3}")
    t = re.search(r"<title[^>]*>(.*?)</title>", r5.text, re.S | re.I)
    print(f"    标题: {re.sub(chr(92)+'s+', ' ', t.group(1)).strip() if t else 'NONE'}")
    done = any(k in r5.text for k in ("お問合せ完了", "完了", "ありがとう"))
    final = r5
else:
    t = re.search(r"<title[^>]*>(.*?)</title>", r4.text, re.S | re.I)
    print(f"    标题: {t.group(1).strip() if t else 'NONE'}")
    done = "お問合せ完了" in r4.text
    final = r4

print(f"\n=== 邮件发出: {done} ===")
json.dump({"marker": MARK, "sent": done, "status": final.status,
           "bytes": len(final.body)},
          open("/mnt/c/Heisenberg/shield/t08_inquiry.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print(f"共 {c.count} 请求")
