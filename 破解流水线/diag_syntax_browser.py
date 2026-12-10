"""定位浏览器里的 SyntaxError: Unexpected token ')' 来源。

关键问题：原始包也报这个错。
可能是：
  A. 我们的 unescape 破坏了什么（但原始也报，排除）
  B. 这个 js 依赖某些全局（如 SystemJS 的 register），单独加载会挂
  C. 确实有语法问题（但 node --check 是 PASS 的）

node --check PASS 但浏览器报 SyntaxError，说明：
  浏览器是 module 或者用了不同解析模式。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

R = Path(r"D:\work-jobs\bxs\code\破解流水线\re_out\browser_verify.json")
if R.exists():
    data = json.loads(R.read_text(encoding="utf-8"))
    for d in data:
        print(f"=== {d['label']}")
        print(f"  js: {Path(d['js']).name}")
        print(f"  loaded={d['loaded']} globals={d['global_keys']}")
        for e in d["errs"]:
            print(f"    - {e[:200]}")

print("\n=== 检查 js 头部（是否 SystemJS / ES module）")
src = Path(r"D:\gamehub-calc\vendor-capture\jili\objects\2d\2d0b428832b7a17b28601c31090c5d8cb63b7a5e6b010ec13b3570e77099e892").read_text(encoding="utf-8", errors="replace")
print(repr(src[:400]))
print("\n=== 尾部")
print(repr(src[-300:]))

print("\n=== 是否含 System.register")
print("  System.register:", src.count("System.register"))
print("  export :", len(re.findall(r"\bexport\s", src)))
print("  import :", len(re.findall(r"\bimport\s", src)))

print("\n=== node --check 再确认")
import subprocess, tempfile
f = Path(tempfile.gettempdir()) / "_v.js"
f.write_text(src, encoding="utf-8")
r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
print(f"  node --check (script): {'PASS' if r.returncode==0 else 'FAIL'}")
if r.returncode:
    print(" ", (r.stderr or "")[:300])

r2 = subprocess.run(["node", "--input-type=module", "--check", str(f)],
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace")
print(f"  node --check (module): {'PASS' if r2.returncode==0 else 'FAIL'}")
if r2.returncode:
    print(" ", (r2.stderr or "")[:300])
