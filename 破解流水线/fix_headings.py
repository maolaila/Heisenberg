import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(r"C:\Heisenberg\通用破解验证报告.md")
t = p.read_text(encoding="utf-8")

fixes = [
    ("## 5. 踩到并修复的 8 个真 bug", "## 6. 踩到并修复的 8 个真 bug"),
    ("## 6. 交付物", "## 7. 交付物"),
    ("## 7. 诚实的边界", "## 8. 诚实的边界"),
    ("## 8. 下一步", "## 9. 下一步"),
]
# 从后往前替换，避免连锁
for a, b in reversed(fixes):
    if a in t:
        t = t.replace(a, b, 1)
        print(f"  {a} -> {b}")

p.write_text(t, encoding="utf-8")
print("done")
