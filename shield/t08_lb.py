import re
import sys

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
c = Client(rotate_every=0, min_gap=0.5, max_gap=1.0)
c.new_session()
c.get(B + "/", fetch_site="none")
r = c.get(B + "/Form/Inquiry/InquiryInput.aspx", fetch_site="same-origin", referer=B + "/")
print("status", r.status, "len", len(r.body))

print("\n---- 所有 __doPostBack ----")
for m in re.finditer(r"javascript:__doPostBack\(([^)]{0,120})\)", r.text):
    print("  ", m.group(1)[:120].replace("&#39;", "'"))

print("\n---- lbConfirm 上下文 ----")
i = r.text.find("lbConfirm")
if i > 0:
    print(r.text[max(0, i - 500):i + 400].replace("\n", " "))
else:
    print("  未找到 lbConfirm")

print("\n---- 是否有 submit 输入 ----")
for m in re.finditer(r'<input[^>]*type="submit"[^>]*>', r.text, re.I):
    print("  ", m.group(0)[:200])
