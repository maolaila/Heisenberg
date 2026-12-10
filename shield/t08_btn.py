import re
import sys

sys.path.insert(0, "/mnt/c/Heisenberg")
sys.stdout.reconfigure(encoding="utf-8")
from shield.proxy import Client

B = "https://marutaka-iryo.co.jp"
c = Client(rotate_every=0, min_gap=0.6, max_gap=1.0)
c.get(B + "/", fetch_site="none")
t = c.get(B + "/Form/Inquiry/InquiryInput.aspx",
          fetch_site="same-origin", referer=B + "/").text

print("## button 元素")
for m in re.finditer(r"<button[^>]*>", t, re.I):
    print("  ", m.group(0)[:160])

print("\n## 步骤指示器上下文（確認/完了 附近）")
for kw in ("確認", "完了"):
    for m in re.finditer(kw, t):
        s = max(0, m.start() - 120)
        frag = re.sub(r"\s+", " ", t[s:m.end() + 60])
        if "step" in frag.lower() or "flow" in frag.lower() or "<li" in frag:
            print(f"  [{kw}] ...{frag[:190]}...")
            break

print("\n## 提交相关 JS")
for m in re.finditer(r"(submit|__doPostBack|WebForm_DoPostBack)[^\n]{0,110}", t):
    print("  ", m.group(0)[:140])

print("\n## 可见的错误提示区（含空的和非空）")
for m in re.finditer(r'<(span|div)[^>]*(?:err|msg|alert|caution)[^>]*>([^<]{0,100})</', t, re.I):
    txt = m.group(2).strip()
    if txt:
        print(f"   {m.group(1)}: {txt[:90]}")

print("\n## 页面里的中文/日文标签行（找确认按钮文案）")
for m in re.finditer(r">([^<>]{2,20}(?:確認|送信|入力|完了)[^<>]{0,10})<", t):
    print("  ", m.group(1).strip())
