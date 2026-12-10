"""T-08 C 最终：入力 -> Confirm.aspx -> 完了（只发 1 封，带标记）。"""
import json
import re
import sys
import time
from urllib.parse import urljoin

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
MARK = "bxs-test-please-ignore-7f3a"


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


c = Client(rotate_every=5, min_gap=0.9, max_gap=1.7)
c.new_session()
c.get(B + "/", fetch_site="none")

# --- 1 入力页
U1 = "/Form/Inquiry/InquiryInput.aspx"
r1 = c.get(B + U1, fetch_site="same-origin", referer=B + "/")
print(f"[1] 入力 {r1.status} {len(r1.body)}B")

f = fields_all(r1.text)
f["__EVENTTARGET"] = "ctl00$ContentPlaceHolder1$lbConfirm"
f["__EVENTARGUMENT"] = ""
f["ctl00$ContentPlaceHolder1$ddlInquiryTitle"] = "商品について"
f["ctl00$ContentPlaceHolder1$tbInquiryText"] = f"[{MARK}] automated test, please ignore."
f["ctl00$ContentPlaceHolder1$tbUserName1"] = "BXS"
f["ctl00$ContentPlaceHolder1$tbUserName2"] = "TEST"
f["ctl00$ContentPlaceHolder1$tbUserNameKana1"] = "ビーエックスエス"
f["ctl00$ContentPlaceHolder1$tbUserNameKana2"] = "テスト"
f["ctl00$ContentPlaceHolder1$tbUserMailAddr"] = "bxs-test@example.com"
f["ctl00$ContentPlaceHolder1$tbUserMailAddrConf"] = "bxs-test@example.com"
f["ctl00$ContentPlaceHolder1$tbTel1"] = "0312345678"

time.sleep(1.5)
r2 = c.post(B + U1, f, referer=B + U1, fetch_site="same-origin")
print(f"[2] POST lbConfirm -> {r2.status} loc={r2.headers.get('location')!r}")

if r2.status != 302:
    print("    未跳转，停止")
    sys.exit(0)

U2 = urljoin(B + U1, r2.headers.get("location"))
time.sleep(1.5)
r3 = c.get(U2, fetch_site="same-origin", referer=B + U1)
print(f"[3] 确认页 {r3.status} {len(r3.body)}B marker={MARK in r3.text}")

# 找确认页的提交按钮
btns = re.findall(r'id="(ctl00_ContentPlaceHolder1_lb\w+)"', r3.text)
print(f"    按钮: {btns}")
send = next((b for b in btns if any(k in b.lower()
                                    for k in ("send", "submit", "exec", "complete", "regist"))), None)
if send is None:
    cands = [b for b in btns if not any(k in b.lower()
                                        for k in ("back", "modify", "cancel", "return"))]
    send = cands[-1] if cands else None
print(f"    选择: {send}")
if send is None:
    print("    找不到提交按钮，停止（未发邮件）")
    sys.exit(0)

f2 = fields_all(r3.text)
f2["__EVENTTARGET"] = send
f2["__EVENTARGUMENT"] = ""
time.sleep(1.8)
r4 = c.post(U2, f2, referer=U2, fetch_site="same-origin")
print(f"[4] 提交 -> {r4.status} loc={r4.headers.get('location')!r} {len(r4.body)}B")

final = r4
if r4.status == 302:
    U3 = urljoin(B + U2, r4.headers.get("location"))
    time.sleep(1.5)
    final = c.get(U3, fetch_site="same-origin", referer=U2)
    print(f"[5] 完了页 {final.status} {len(final.body)}B url={U3}")

done = any(k in final.text for k in ("お問合せ完了", "送信しました", "ありがとう"))
print(f"\n=== 邮件发出: {done} ===")
title = re.search(r"<title[^>]*>(.*?)</title>", final.text, re.S | re.I)
if title:
    print("    标题:", re.sub(r"\s+", " ", title.group(1)).strip())

json.dump({"marker": MARK, "sent": done,
           "flow": [{"s": 1, "st": r1.status},
                    {"s": 2, "st": r2.status, "loc": r2.headers.get("location")},
                    {"s": 3, "st": r3.status, "marker": MARK in r3.text,
                     "buttons": btns, "picked": send},
                    {"s": 4, "st": r4.status, "loc": r4.headers.get("location")},
                    {"s": 5, "st": final.status, "done": done}]},
          open("/mnt/c/Heisenberg/shield/t08_inquiry.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print(f"共 {c.count} 请求")
