"""T-08 C：走完整询价流程 入力 -> 確認 -> 完了（只发 1 封，带标记）。

关键：提交按钮是 LinkButton，必须用 __EVENTTARGET 触发。
"""
import json
import re
import sys
import time

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
MARK = "bxs-test-please-ignore-7f3a"


def hidden(html: str) -> dict:
    out = {}
    for m in re.finditer(r'<input[^>]*type="hidden"[^>]*>', html, re.I):
        tag = m.group(0)
        n = re.search(r'name="([^"]*)"', tag)
        v = re.search(r'value="([^"]*)"', tag)
        if n:
            out[n.group(1)] = (v.group(1) if v else "")
    return out


def step_name(t: str) -> str:
    if "お問合せ完了" in t and "c-step-indicator__item--name" in t:
        # 看哪个 step 是 active
        m = re.search(r'class="c-step-indicator__item[^"]*is-current[^"]*"[^>]*>.*?'
                      r'c-step-indicator__item--name">\s*([^<]+)', t, re.S)
        if m:
            return m.group(1).strip()
    if "lbConfirm" in t:
        return "入力"
    return "?"


def lbuttons(t: str) -> list[str]:
    return sorted(set(re.findall(
        r'href="javascript:__doPostBack\(&#39;(ctl00\$ContentPlaceHolder1\$[^&]+)&#39;', t)))


c = Client(rotate_every=5, min_gap=0.8, max_gap=1.6)
c.new_session()
c.get(B + "/", fetch_site="none")

URL = B + "/Form/Inquiry/InquiryInput.aspx"
r = c.get(URL, fetch_site="same-origin", referer=B + "/")
print(f"[1] 入力页 {r.status} {len(r.body)}B  LinkButton={lbuttons(r.text)}")

hd = hidden(r.text)
form = {
    "__EVENTTARGET": "ctl00$ContentPlaceHolder1$lbConfirm",
    "__EVENTARGUMENT": "",
    "__VIEWSTATE": hd.get("__VIEWSTATE", ""),
    "__VIEWSTATEGENERATOR": hd.get("__VIEWSTATEGENERATOR", ""),
    "__EVENTVALIDATION": hd.get("__EVENTVALIDATION", ""),
    "ctl00$ContentPlaceHolder1$ddlInquiryTitle": "商品について",
    "ctl00$ContentPlaceHolder1$hfProductTitlePrefix": hd.get(
        "ctl00$ContentPlaceHolder1$hfProductTitlePrefix", ""),
    "ctl00$ContentPlaceHolder1$tbInquiryText": f"[{MARK}] automated test, please ignore.",
    "ctl00$ContentPlaceHolder1$tbUserName1": "BXS",
    "ctl00$ContentPlaceHolder1$tbUserName2": "TEST",
    "ctl00$ContentPlaceHolder1$tbUserNameKana1": "ビーエックスエス",
    "ctl00$ContentPlaceHolder1$tbUserNameKana2": "テスト",
    "ctl00$ContentPlaceHolder1$tbUserMailAddr": "bxs-test@example.com",
    "ctl00$ContentPlaceHolder1$tbUserMailAddrConf": "bxs-test@example.com",
    "ctl00$ContentPlaceHolder1$tbTel1": "0312345678",
}
time.sleep(1.2)
r2 = c.post(URL, form, referer=URL, fetch_site="same-origin")
t2 = r2.text
print(f"[2] POST lbConfirm -> {r2.status} {len(r2.body)}B  "
      f"LinkButton={lbuttons(t2)}")
print(f"    标记是否出现在确认页: {MARK in t2}")
for kw in ("確認", "送信", "戻る", "修正"):
    print(f"    '{kw}': {t2.count(kw)}")

# 确认页 -> 找提交按钮
btns = lbuttons(t2)
print(f"\n[3] 确认页按钮: {btns}")
if not btns:
    print("    没有 LinkButton，停止（不发邮件）")
    sys.exit(0)

# 选不是"返回/修正"的那个（通常 lbSend / lbComplete / lbSubmit）
send = None
for b in btns:
    if any(k in b.lower() for k in ("send", "complete", "submit", "regist", "exec")):
        send = b
        break
if send is None:
    # 排除 back / modify / cancel
    cands = [b for b in btns if not any(k in b.lower() for k in ("back", "modify", "cancel", "return"))]
    send = cands[-1] if cands else None
print(f"    选择提交按钮: {send}")
if send is None:
    print("    无法确定提交按钮，停止")
    sys.exit(0)

hd2 = hidden(t2)
form2 = dict(hd2)
form2["__EVENTTARGET"] = send
form2["__EVENTARGUMENT"] = ""
time.sleep(1.5)
r3 = c.post(URL, form2, referer=URL, fetch_site="same-origin")
t3 = r3.text
done = "お問合せ完了" in t3 or "ありがとう" in t3 or "送信しました" in t3
print(f"[4] 提交 -> {r3.status} {len(r3.body)}B  完了={done}")
for kw in ("完了", "ありがとう", "送信"):
    print(f"    '{kw}': {t3.count(kw)}")

title = re.search(r"<title[^>]*>(.*?)</title>", t3, re.S | re.I)
print(f"    标题: {re.sub(r'[[:space:]]+', ' ', title.group(1)).strip() if title else 'NONE'}")

json.dump({"marker": MARK, "steps": [
    {"step": 1, "status": r.status, "bytes": len(r.body)},
    {"step": 2, "status": r2.status, "bytes": len(r2.body),
     "marker_visible": MARK in t2, "buttons": btns},
    {"step": 3, "status": r3.status, "bytes": len(r3.body), "completed": done,
     "button": send},
], "email_sent": done},
    open("/mnt/c/Heisenberg/shield/t08_inquiry.json", "w", encoding="utf-8"),
    ensure_ascii=False, indent=1)
print(f"\n共 {c.count} 请求")
