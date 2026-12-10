"""T-08 C 修正：用 WebForm_PostBackOptions 的完整字段重做询价提交。

ASP.NET 的 LinkButton + ValidationGroup 提交需要：
  __EVENTTARGET=<id>
  __EVENTARGUMENT=
  __VIEWSTATE / __VIEWSTATEGENERATOR / __EVENTVALIDATION
  以及 **validation 相关的隐藏域**（若有）
再加所有表单字段值。
"""
import json
import re
import sys
import time

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
URL = B + "/Form/Inquiry/InquiryInput.aspx"
MARK = "bxs-test-please-ignore-7f3a"


def hidden_all(html: str) -> dict:
    out = {}
    for m in re.finditer(r'<input[^>]*>', html, re.I):
        tag = m.group(0)
        if 'type="hidden"' not in tag.lower():
            continue
        n = re.search(r'name="([^"]*)"', tag)
        v = re.search(r'value="([^"]*)"', tag)
        if n:
            out[n.group(1)] = (v.group(1) if v else "")
    return out


def fields_all(html: str) -> dict:
    """抓所有 input/select/textarea 的 name 与默认值。"""
    out = {}
    for m in re.finditer(r'<(input|select|textarea)[^>]*>', html, re.I):
        tag = m.group(0)
        n = re.search(r'name="([^"]*)"', tag)
        if not n:
            continue
        name = n.group(1)
        if 'type="checkbox"' in tag.lower() or 'type="radio"' in tag.lower():
            if "checked" in tag.lower():
                v = re.search(r'value="([^"]*)"', tag)
                out[name] = v.group(1) if v else "on"
            continue
        v = re.search(r'value="([^"]*)"', tag)
        out[name] = v.group(1) if v else ""
    # select 选第一个非空 option
    for m in re.finditer(r'<select[^>]*name="([^"]*)"[^>]*>(.*?)</select>', html, re.S | re.I):
        name, body = m.group(1), m.group(2)
        opts = re.findall(r'<option[^>]*value="([^"]*)"', body)
        out[name] = next((o for o in opts if o), out.get(name, ""))
    # textarea 内容
    for m in re.finditer(r'<textarea[^>]*name="([^"]*)"[^>]*>(.*?)</textarea>', html, re.S | re.I):
        out[m.group(1)] = m.group(2).strip()
    return out


def postback_targets(html: str) -> list[tuple[str, str, str]]:
    """返回 [(name, eventTarget, eventArgument, validation)]"""
    res = []
    for m in re.finditer(
            r'WebForm_PostBackOptions\(&quot;([^&]*)&quot;,\s*&quot;([^&]*)&quot;,'
            r'\s*(\w+),\s*&quot;([^&]*)&quot;,\s*&quot;([^&]*)&quot;,', html):
        res.append((m.group(1), m.group(4), m.group(5), m.group(1)))
    return res


def page_state(t: str) -> str:
    """判断当前在哪个步骤。"""
    if "lbConfirm" in t:
        return "input"
    if re.search(r"(確認|send|送信|完了).{0,80}(lbSend|lbSubmit|lbExec|lbComplete)", t):
        return "confirm"
    for kw, name in (("お問合せ完了", "done"), ("送信しました", "done"),
                     ("ありがとう", "done")):
        if kw in t:
            return name
    return "unknown"


c = Client(rotate_every=5, min_gap=0.9, max_gap=1.7)
c.new_session()
c.get(B + "/", fetch_site="none")

# ---- step1: 入力页
r = c.get(URL, fetch_site="same-origin", referer=B + "/")
print(f"[1] {r.status} {len(r.body)}B state={page_state(r.text)}")
pb = postback_targets(r.text)
print(f"    PostBack options: {pb}")

f = fields_all(r.text)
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
r2 = c.post(URL, f, referer=URL, fetch_site="same-origin")
print(f"[2] {r2.status} {len(r2.body)}B state={page_state(r2.text)} "
      f"marker={MARK in r2.text}")

if page_state(r2.text) != "confirm":
    print("    未到确认页，看错误提示：")
    for m in re.finditer(r'class="error_inline"[^>]*>([^<]{1,90})</', r2.text):
        if m.group(1).strip():
            print("      ", m.group(1).strip())
    for m in re.finditer(r'<span[^>]*class="c-form__item--notice"[^>]*>([^<]{1,90})</',
                         r2.text):
        print("      notice:", m.group(1).strip())
    json.dump({"stage": "input", "status": r2.status}, open(
        "/mnt/c/Heisenberg/shield/t08_inquiry.json", "w", encoding="utf-8"))
    sys.exit(0)

# ---- step2: 确认页，找提交按钮
print(f"    确认页 PostBack: {postback_targets(r2.text)}")
f2 = fields_all(r2.text)
cands = []
for m in re.finditer(r'id="(ctl00_ContentPlaceHolder1_lb\w+)"', r2.text):
    cands.append(m.group(1))
print(f"    候选按钮: {cands}")
send = next((x for x in cands if any(k in x.lower()
                                     for k in ("send", "submit", "exec", "complete", "regist"))), None)
if send is None:
    cands2 = [x for x in cands if not any(k in x.lower() for k in ("back", "modify", "cancel"))]
    send = cands2[-1] if cands2 else None
print(f"    选择: {send}")
if send is None:
    print("    找不到提交按钮，停止（不发邮件）")
    sys.exit(0)

f2["__EVENTTARGET"] = send
f2["__EVENTARGUMENT"] = ""
time.sleep(1.6)
r3 = c.post(URL, f2, referer=URL, fetch_site="same-origin")
st = page_state(r3.text)
print(f"[3] {r3.status} {len(r3.body)}B state={st}")
sent = st == "done"
print(f"    邮件是否发出: {sent}")

json.dump({"marker": MARK, "sent": sent, "steps": [
    {"s": 1, "st": r.status, "b": len(r.body)},
    {"s": 2, "st": r2.status, "b": len(r2.body), "marker": MARK in r2.text,
     "buttons": cands},
    {"s": 3, "st": r3.status, "b": len(r3.body), "button": send, "state": st},
]}, open("/mnt/c/Heisenberg/shield/t08_inquiry.json", "w", encoding="utf-8"),
    ensure_ascii=False, indent=1)
print(f"\n共 {c.count} 请求")
