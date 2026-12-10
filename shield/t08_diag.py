"""逐步骤诊断：哪一步的 POST 失败。每步独立捕获异常并继续。"""
import re
import sys
import time
from urllib.parse import urljoin

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
MARK = "bxs-diag-4a19"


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


c = Client(rotate_every=0, min_gap=0.8, max_gap=1.3, timeout=60)
c.new_session()
print("session:", c.get(B + "/", fetch_site="none").status)

U1 = "/Form/Inquiry/InquiryInput.aspx"
r1 = c.get(B + U1, fetch_site="same-origin", referer=B + "/")
print(f"[1] input {r1.status} {len(r1.body)}B  fields={len(fields_all(r1.text))}")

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
try:
    r2 = c.post(B + U1, f, referer=B + U1, fetch_site="same-origin")
    print(f"[2] POST input -> {r2.status} {len(r2.body)}B loc={r2.headers.get('location')!r}")
except Exception as e:
    print(f"[2] POST input EXC {e}")
    sys.exit(1)

if r2.status != 302:
    print("    没跳转，看错误：")
    for m in re.finditer(r'class="error_inline"[^>]*>([^<]+)<', r2.text):
        print("      ", m.group(1).strip())
    sys.exit(1)

U2 = urljoin(B + U1, r2.headers["location"])
time.sleep(1.5)
r3 = c.get(U2, fetch_site="same-origin", referer=B + U1)
print(f"[3] confirm {r3.status} {len(r3.body)}B marker={MARK in r3.text}")

f2 = fields_all(r3.text)
print(f"    confirm fields: {len(f2)}  viewstate_len="
      f"{len(f2.get('__VIEWSTATE', ''))}")
f2["__EVENTTARGET"] = "ctl00$ContentPlaceHolder1$lbSend"
f2["__EVENTARGUMENT"] = ""

# 关键：多次尝试，每次失败打印
for attempt in range(4):
    time.sleep(2.0)
    try:
        r4 = c.post(B + U2, f2, referer=B + U2, fetch_site="same-origin")
        print(f"[4.{attempt}] POST confirm -> {r4.status} {len(r4.body)}B "
              f"loc={r4.headers.get('location')!r}")
        break
    except Exception as e:
        print(f"[4.{attempt}] EXC {type(e).__name__}: {e}")
        if attempt == 3:
            sys.exit(1)

# 判断最终页
target = r4
if r4.status == 302:
    U3 = urljoin(B + U2, r4.headers["location"])
    time.sleep(1.5)
    target = c.get(U3, fetch_site="same-origin", referer=B + U2)
    print(f"[5] final {target.status} {len(target.body)}B {U3}")

t = re.search(r"<title[^>]*>(.*?)</title>", target.text, re.S | re.I)
print(f"    标题: {t.group(1).strip() if t else 'NONE'}")
done = any(k in target.text for k in ("お問合せ完了", "ありがとう", "送信しました"))
print(f"\n=== 邮件发出: {done} ===")
