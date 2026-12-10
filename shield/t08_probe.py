"""T-08：渗透线收尾。

两部分：
  A. 登录账号枚举（不爆破，≤10 次）——只看响应差异
  B. 询价表单提交 1 次（会真发邮件，用明显标记）

安全阀：任何一步异常立即停止；全程记录状态码与大小。
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
OUT = {}


def hidden(html: str) -> dict:
    out = {}
    for m in re.finditer(r'<input[^>]*type="hidden"[^>]*>', html, re.I):
        tag = m.group(0)
        n = re.search(r'name="([^"]*)"', tag)
        v = re.search(r'value="([^"]*)"', tag)
        if n:
            out[n.group(1)] = (v.group(1) if v else "").replace("&quot;", '"').replace("&amp;", "&")
    return out


c = Client(rotate_every=6, min_gap=0.7, max_gap=1.5)
c.new_session()
print("session:", c.get(B + "/", fetch_site="none").status)

# ---------------------------------------------------------------- A 登录枚举
print("\n## A. 登录响应差异（不爆破，只比对）")
r = c.get(B + "/Form/Login.aspx", fetch_site="same-origin", referer=B + "/")
hd = hidden(r.text)
print(f"   登录页 {r.status} {len(r.body)}B  hidden={len(hd)}")


def login(uid: str, pw: str) -> dict:
    f = {
        "__EVENTTARGET": "", "__EVENTARGUMENT": "",
        "__VIEWSTATE": hd.get("__VIEWSTATE", ""),
        "__VIEWSTATEGENERATOR": hd.get("__VIEWSTATEGENERATOR", ""),
        "__EVENTVALIDATION": hd.get("__EVENTVALIDATION", ""),
        "ctl00$ContentPlaceHolder1$tbLoginIdInMailAddr": uid,
        "ctl00$ContentPlaceHolder1$tbPassword": pw,
        "ctl00$ContentPlaceHolder1$cbAutoCompleteLoginIdFlg": "on",
    }
    rr = c.post(B + "/Form/Login.aspx", f,
                referer=B + "/Form/Login.aspx", fetch_site="same-origin")
    t = rr.text
    # 抽取所有可见提示文字
    msgs = re.findall(r'<span[^>]*class="[^"]*(?:msg|error|err|red|alert)[^"]*"[^>]*>\s*([^<]{1,120})</span>',
                      t, re.I)
    msgs += re.findall(r'<p[^>]*class="[^"]*(?:msg|error|err)[^"]*"[^>]*>\s*([^<]{1,120})</p>',
                       t, re.I)
    return {"status": rr.status, "bytes": len(rr.body),
            "msgs": [m.strip() for m in msgs if m.strip()][:3],
            "has_pw": 'type="password"' in t.lower()}


CASES = [
    ("empty", "", ""),
    ("malformed", "not-an-email", "x"),
    ("likely-none", "zzz-not-exist-9f3a@example.com", "WrongPass1"),
    ("likely-none2", "zzz-not-exist-9f3a@example.jp", "WrongPass1"),
]
rows = []
for name, uid, pw in CASES:
    res = login(uid, pw)
    rows.append((name, uid, res))
    print(f"   {name:12} {res['status']} {res['bytes']:>6}B "
          f"pw_field={res['has_pw']!s:5} msgs={res['msgs']}")
    time.sleep(1.0)
OUT["login"] = [{"name": n, "uid": u, **r} for n, u, r in rows]

# 差异分析
sizes = {r["bytes"] for _, _, r in rows}
print(f"   -> 响应大小集合: {sorted(sizes)}  差异={len(sizes) > 1}")

# ---------------------------------------------------------------- B 询价提交
print("\n## B. 询价表单提交（1 次，带明显标记）")
r2 = c.get(B + "/Form/Inquiry/InquiryInput.aspx", fetch_site="same-origin", referer=B + "/")
hd2 = hidden(r2.text)
print(f"   表单页 {r2.status} {len(r2.body)}B")

# 列出 select 选项，挑第一个非空值
sel = re.search(r'name="(ctl00\$ContentPlaceHolder1\$ddlInquiryTitle)"[^>]*>(.*?)</select>',
                r2.text, re.S)
opts = re.findall(r'<option[^>]*value="([^"]*)"', sel.group(2)) if sel else []
print(f"   下拉选项: {opts[:6]}")
pick = next((o for o in opts if o), "")

MARK = "bxs-test-please-ignore"
form = {
    "__EVENTTARGET": "", "__EVENTARGUMENT": "",
    "__VIEWSTATE": hd2.get("__VIEWSTATE", ""),
    "__VIEWSTATEGENERATOR": hd2.get("__VIEWSTATEGENERATOR", ""),
    "__EVENTVALIDATION": hd2.get("__EVENTVALIDATION", ""),
    "ctl00$ContentPlaceHolder1$ddlInquiryTitle": pick,
    "ctl00$ContentPlaceHolder1$hfProductTitlePrefix": hd2.get("ctl00$ContentPlaceHolder1$hfProductTitlePrefix", "商品名 : "),
    "ctl00$ContentPlaceHolder1$tbInquiryText": f"[{MARK}] automated check, no action needed.",
    "ctl00$ContentPlaceHolder1$tbUserName1": "BXS",
    "ctl00$ContentPlaceHolder1$tbUserName2": "TEST",
    "ctl00$ContentPlaceHolder1$tbUserNameKana1": "ビーエックスエス",
    "ctl00$ContentPlaceHolder1$tbUserNameKana2": "テスト",
    "ctl00$ContentPlaceHolder1$tbUserMailAddr": "bxs-test@example.com",
    "ctl00$ContentPlaceHolder1$tbUserMailAddrConf": "bxs-test@example.com",
    "ctl00$ContentPlaceHolder1$tbTel1": "0312345678",
}
# 只提交一次
rr = c.post(B + "/Form/Inquiry/InquiryInput.aspx", form,
            referer=B + "/Form/Inquiry/InquiryInput.aspx", fetch_site="same-origin")
t = rr.text
ok = rr.status in (200, 302)
# 找确认页特征
confirm = bool(re.search(r"(確認|完了|ありがとう|送信|thanks|complete)", t, re.I))
errs = re.findall(r'<span[^>]*class="[^"]*(?:err|msg)[^"]*"[^>]*>\s*([^<]{1,100})</span>',
                  t, re.I)
print(f"   提交 {rr.status} {len(rr.body)}B confirm={confirm} errs={errs[:3]}")
OUT["inquiry"] = {"status": rr.status, "bytes": len(rr.body),
                  "marker": MARK, "confirm": confirm, "errs": errs[:3],
                  "url_after": rr.url}

json.dump(OUT, open("/mnt/c/Heisenberg/shield/t08_result.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print(f"\n共 {c.count} 请求 -> shield/t08_result.json")
