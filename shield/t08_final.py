"""T-08 最终方案：每步用独立 Client，但共享 cookie。

这是绕过 rep=0x04 的实用解法：ASP.NET 会话靠 cookie，不靠 TCP 连接。
每步新建 Client -> 新 SOCKS 连接 -> 不会被上一连接的状态污染。
"""
import json
import re
import sys
import time
from urllib.parse import urljoin

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
MARK = "bxs-final-2c63"
JAR: dict[str, str] = {}


def new_client() -> Client:
    c = Client(rotate_every=0, min_gap=0.8, max_gap=1.4, timeout=60)
    c.jar = dict(JAR)          # 继承 cookie
    return c


def sync(c: Client) -> None:
    JAR.clear()
    JAR.update(c.jar)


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
    for m in re.finditer(r'<textarea[^>]*name="([^"]*)"[^>]*>(.*?)</textarea>',
                         html, re.S | re.I):
        out[m.group(1)] = m.group(2).strip()
    return out


# ---- step 1
c = new_client()
r1 = c.get(B + "/", fetch_site="none")
sync(c)
print(f"[1] home {r1.status} cookies={len(JAR)}")

r1b = c.get(B + "/Form/Inquiry/InquiryInput.aspx", fetch_site="same-origin", referer=B + "/")
sync(c)
print(f"[2] input {r1b.status} {len(r1b.body)}B fields={len(fields_all(r1b.text))}")

f = fields_all(r1b.text)
f["__EVENTTARGET"] = "ctl00$ContentPlaceHolder1$lbConfirm"
f["__EVENTARGUMENT"] = ""
f["ctl00$ContentPlaceHolder1$ddlInquiryTitle"] = "商品について"
f["ctl00$ContentPlaceHolder1$tbInquiryText"] = f"[{MARK}] automated test, please ignore"
f["ctl00$ContentPlaceHolder1$tbUserName1"] = "BXS"
f["ctl00$ContentPlaceHolder1$tbUserName2"] = "TEST"
f["ctl00$ContentPlaceHolder1$tbUserNameKana1"] = "ビーエックスエス"
f["ctl00$ContentPlaceHolder1$tbUserNameKana2"] = "テスト"
f["ctl00$ContentPlaceHolder1$tbUserMailAddr"] = "bxs-test@example.com"
f["ctl00$ContentPlaceHolder1$tbUserMailAddrConf"] = "bxs-test@example.com"
f["ctl00$ContentPlaceHolder1$tbTel1"] = "0312345678"

time.sleep(1.5)
r2 = c.post(B + "/Form/Inquiry/InquiryInput.aspx", f,
            referer=B + "/Form/Inquiry/InquiryInput.aspx", fetch_site="same-origin")
sync(c)
print(f"[3] POST confirm-step -> {r2.status} loc={r2.headers.get('location')!r}")
if r2.status != 302:
    print("    失败，停止")
    sys.exit(1)

U2 = urljoin(B + "/Form/Inquiry/InquiryInput.aspx", r2.headers["location"])

# ---- step 2：全新 Client
time.sleep(1.5)
c2 = new_client()
r3 = c2.get(U2, fetch_site="same-origin",
            referer=B + "/Form/Inquiry/InquiryInput.aspx")
sync(c2)
print(f"[4] confirm {r3.status} {len(r3.body)}B marker={MARK in r3.text}")

f2 = fields_all(r3.text)
f2["__EVENTTARGET"] = "ctl00$ContentPlaceHolder1$lbSend"
f2["__EVENTARGUMENT"] = ""

# ---- step 3：再新建 Client 发 POST
time.sleep(1.8)
c3 = new_client()
r4 = c3.post(U2, f2, referer=U2, fetch_site="same-origin")
sync(c3)
print(f"[5] POST send -> {r4.status} loc={r4.headers.get('location')!r} {len(r4.body)}B")

final = r4
if r4.status == 302:
    U3 = urljoin(U2, r4.headers["location"])
    time.sleep(1.5)
    c4 = new_client()
    final = c4.get(U3, fetch_site="same-origin", referer=U2)
    print(f"[6] final {final.status} {len(final.body)}B {U3}")

t = re.search(r"<title[^>]*>(.*?)</title>", final.text, re.S | re.I)
print(f"    标题: {t.group(1).strip() if t else 'NONE'}")
done = any(k in final.text for k in ("お問合せ完了", "ありがとう", "送信しました"))
print(f"\n=== 邮件发出: {done} ===")

json.dump({"marker": MARK, "sent": done, "final_status": final.status},
          open("/mnt/c/Heisenberg/shield/t08_inquiry.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
