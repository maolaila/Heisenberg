"""确认询价提交是否真的走到确认页/完成页（不重复提交）。

只读：先看确认页有没有"确认/发送"按钮，判断目前停在哪一步。
"""
import re
import sys

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"

c = Client(rotate_every=0, min_gap=0.6, max_gap=1.2)
c.new_session()
c.get(B + "/", fetch_site="none")

r = c.get(B + "/Form/Inquiry/InquiryInput.aspx",
          fetch_site="same-origin", referer=B + "/")
t = r.text

print(f"status={r.status} bytes={len(r.body)}")

print("\n## 页面标题")
m = re.search(r"<title[^>]*>(.*?)</title>", t, re.S | re.I)
print("  ", re.sub(r"\s+", " ", m.group(1)).strip() if m else "NONE")

print("\n## 所有按钮 / 提交控件")
for m in re.finditer(r'<input[^>]*type="(?:submit|button)"[^>]*>', t, re.I):
    tag = m.group(0)
    v = re.search(r'value="([^"]*)"', tag)
    n = re.search(r'name="([^"]*)"', tag)
    print(f"   value={(v.group(1) if v else '')!r:20} name={(n.group(1) if n else '')!r}")

print("\n## 页面里出现的步骤关键词")
for kw in ("確認", "送信", "完了", "戻る", "入力", "ありがとう"):
    print(f"   {kw}: {t.count(kw)}")

print("\n## 表单 action")
for m in re.finditer(r'<form[^>]*action="([^"]*)"', t, re.I):
    print("   ", m.group(1))

print("\n## 是否有确认页才有的字段（隐藏的确认用）")
for m in re.finditer(r'name="(ctl00\$ContentPlaceHolder1\$[^"]*)"', t):
    print("   ", m.group(1))
