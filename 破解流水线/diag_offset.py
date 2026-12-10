"""精确看 target.js:1:869580 附近是什么（原始包）。"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
P = Path(r"D:\gamehub-calc\vendor-capture\jili\objects\2d\2d0b428832b7a17b28601c31090c5d8cb63b7a5e6b010ec13b3570e77099e892")
src = P.read_text(encoding="utf-8", errors="replace")

for pos in (869580, 869711):
    print(f"=== offset {pos}")
    print(f"  ±200: {src[max(0,pos-200):pos+200]!r}")
    print()

# 检查是否有动态代码生成（fromCharCode 构造的函数）
print("=== 是否有动态执行")
for kw in ("new Function", "eval(", "fromCharCode"):
    print(f"  {kw!r}: {src.count(kw)}")

# 找 fromCharCode 附近（Jscrambler 常用它生成代码）
i = src.find("fromCharCode")
if i > 0:
    print(f"\n=== fromCharCode @{i}")
    print(f"  {src[max(0,i-300):i+400]!r}")
