"""在本地项目目录装 babel 工具链（不依赖全局 node_modules 路径）。

calc 上没装 VS，webcrack 的 isolated-vm 编译失败。
改用纯 JS 的 babel 工具链：parser / traverse / generator / types。
这些是 100% JavaScript，无原生依赖。
"""
import json
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
TOOLS = Path(r"D:\work-jobs\bxs\unpack")
TOOLS.mkdir(parents=True, exist_ok=True)

pkg = {
    "name": "bxs-unpack",
    "private": True,
    "version": "1.0.0",
    "description": "AST-based JS unpacking toolkit",
    "dependencies": {
        "@babel/parser": "^7.26.0",
        "@babel/traverse": "^7.26.0",
        "@babel/generator": "^7.26.0",
        "@babel/types": "^7.26.0",
    },
}
(TOOLS / "package.json").write_text(json.dumps(pkg, indent=2), encoding="utf-8")
print("package.json 已写:", TOOLS / "package.json")

print("\n=== npm install（本地目录，无全局路径问题）")
r = subprocess.run(
    ["npm", "install", "--no-audit", "--no-fund", "--loglevel=error"],
    cwd=str(TOOLS), capture_output=True, text=True,
    encoding="utf-8", errors="replace", shell=True, timeout=900)
print("rc =", r.returncode)
if r.returncode:
    print(((r.stdout or "") + (r.stderr or ""))[-1200:])

print("\n=== 验证")
test = r"""const p=require('@babel/parser');
const t=require('@babel/traverse').default;
const g=require('@babel/generator').default;
try{
  const ast=p.parse('var a=1; function f(x){return x*2}');
  let n=0; t(ast,{Identifier(){n++}});
  console.log('babel OK, identifiers='+n+', gen='+g(ast).code);
}catch(e){console.log('ERR',e.message)}
"""
tf = TOOLS / "_t.js"
tf.write_text(test, encoding="utf-8")
r2 = subprocess.run(["node", str(tf)], cwd=str(TOOLS), capture_output=True,
                    text=True, encoding="utf-8", errors="replace", shell=True)
print((r2.stdout or r2.stderr or "").strip()[:300])
