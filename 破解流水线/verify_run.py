"""验证剥离后的代码能否在 Node 里真的跑起来（语法 + 初步执行）。

注意：这是浏览器 bundle（需要 window/document），所以：
  - 先用 node --check 验语法
  - 再用最小 DOM stub 尝试执行
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
OUT = Path(r"C:\Heisenberg\破解流水线\re_out")

FILES = [
    ("原文件", Path(r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js")),
    ("展平后", OUT / "index.2676d.deflat.js"),
    ("反调试剥离后", OUT / "index.2676d.deflat.anti-debug.js"),
    ("可运行版", OUT / "index.2676d.deflat.runnable.js"),
]

print("=== 语法检查（node --check）")
for name, f in FILES:
    if not f.exists():
        print(f"  {name:14} 缺失")
        continue
    r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    ok = r.returncode == 0
    print(f"  {name:14} {'PASS' if ok else 'FAIL'} {len(f.read_text(encoding='utf-8', errors='replace')):,} chars")
    if not ok:
        print("    ", (r.stderr or "")[:300].replace("\n", " "))

# 最小 DOM stub 执行
STUB = r"""
// 最小浏览器环境
global.window = global;
global.self = global;
global.document = {
  createElement: () => ({ style:{}, appendChild(){}, setAttribute(){}, addEventListener(){} }),
  getElementsByTagName: () => [],
  querySelector: () => null,
  querySelectorAll: () => [],
  addEventListener(){}, removeEventListener(){},
  body: { appendChild(){}, style:{} },
  documentElement: { style:{} },
  cookie: '',
  readyState: 'complete',
  location: { href:'https://x/', protocol:'https:', host:'x', hostname:'x', pathname:'/', search:'', hash:'' },
};
global.navigator = { userAgent:'Mozilla/5.0 Chrome/131', language:'ja', platform:'Win32', webdriver:false, cookieEnabled:true };
global.location = global.document.location;
global.localStorage = { _d:{}, getItem(k){return this._d[k]||null}, setItem(k,v){this._d[k]=String(v)}, removeItem(k){delete this._d[k]} };
global.sessionStorage = global.localStorage;
global.screen = { width:1920, height:1080, availWidth:1920, availHeight:1080 };
global.performance = global.performance || { now: () => Date.now() };
global.requestAnimationFrame = (f) => setTimeout(()=>f(Date.now()), 16);
global.cancelAnimationFrame = (id) => clearTimeout(id);
global.addEventListener = () => {};
global.removeEventListener = () => {};
global.XMLHttpRequest = function(){ this.open=()=>{}; this.send=()=>{}; this.setRequestHeader=()=>{}; this.addEventListener=()=>{}; };
global.fetch = () => Promise.resolve({ ok:true, json:()=>Promise.resolve({}), text:()=>Promise.resolve('') });
global.MutationObserver = function(){ this.observe=()=>{}; this.disconnect=()=>{}; };
global.WebSocket = function(){ this.send=()=>{}; this.close=()=>{}; this.addEventListener=()=>{}; };
global.crypto = { getRandomValues:(a)=>a };
global.console = console;
"""


def try_run(f: Path) -> tuple[bool, str]:
    idx = f.read_text(encoding="utf-8", errors="replace")
    test = STUB + "\ntry {\n" + idx + "\n;global.__OK__=1;\n} catch(e) { console.log('ERR:', String(e).slice(0,300)); }\nconsole.log('done', global.__OK__||0);\n"
    tmp = OUT / "_try_run.js"
    tmp.write_text(test, encoding="utf-8")
    r = subprocess.run(["node", "--max-old-space-size=2048", str(tmp)],
                       capture_output=True, text=True, timeout=120,
                       encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    return ("done 1" in out or "__OK__" in out), out[-500:]


print("\n=== 最小 DOM stub 执行（120s 超时）")
for name, f in FILES:
    if not f.exists():
        continue
    try:
        ok, out = try_run(f)
        print(f"  {name:14} {'EXEC-OK' if ok else 'exec-incomplete'}")
        print(f"    {out.strip().splitlines()[-1][:140] if out.strip() else '(no output)'}")
    except subprocess.TimeoutExpired:
        print(f"  {name:14} TIMEOUT (>120s)")
    except Exception as e:
        print(f"  {name:14} EXC {e}")
