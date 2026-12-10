"""用 @babel/parser 精确定位语法错误（纯 JS，不需要编译）。

先装 babel 三件套。
"""
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

print("=== 安装 babel（纯 JS，免编译）")
r = subprocess.run(
    ["npm", "i", "-g", "@babel/parser", "@babel/traverse",
     "@babel/generator", "@babel/types"],
    capture_output=True, text=True, encoding="utf-8", errors="replace",
    shell=True)
print("rc =", r.returncode)
tail = (r.stdout or "") + (r.stderr or "")
print(tail[-800:])

print("\n=== 验证")
r2 = subprocess.run(
    ["node", "-e",
     "const p=require('@babel/parser');"
     "try{p.parse('var a=1;');console.log('babel OK')}catch(e){console.log('ERR',e.message)}"],
    capture_output=True, text=True, encoding="utf-8", errors="replace",
    shell=True)
print((r2.stdout or r2.stderr or "").strip()[:200])
