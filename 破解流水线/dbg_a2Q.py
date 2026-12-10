"""看 a2Q（最大状态机）的转移为什么只走了 2 步。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, "C:/Heisenberg/破解流水线")
sys.stdout.reconfigure(encoding="utf-8")
from deflatten import FLAT_RE, flatten_block, match_brace, split_cases

src = Path(r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js").read_text(
    encoding="utf-8", errors="replace")

for m in FLAT_RE.finditer(src):
    if m.group(1) != "a2Q":
        continue
    b = flatten_block(src, m)
    print(f"state={b.state} init={b.init} exit={b.exit} cases={len(b.cases)}")
    print(f"visited: {b.order}")
    print(f"\n=== case {b.init} 的代码 ===")
    code = b.cases.get(b.init, "")
    print(code[:700])
    print(f"\n=== 转移检测测试 ===")
    for pat, desc in [
        (rf"\b{a2Q}\s*=\s*(\d+)\s*;", "S=N;"),
        (rf"\b{a2Q}\s*=\s*[^;]*?\?\s*(\d+)\s*:\s*(\d+)\s*;", "S=c?A:B;"),
        (rf"\b{a2Q}\s*=\s*([A-Za-z_$][\w$]*)\s*;", "S=var;"),
    ]:
        pass
    st = "a2Q"
    for pat, desc in [
        (rf"\b{st}\s*=\s*[^;]*?\?\s*(\d+)\s*:\s*(\d+)\s*;", "S=c?A:B;"),
        (rf"\b{st}\s*=\s*(\d+)\s*;", "S=N;"),
        (rf"\b{st}\s*=\s*([A-Za-z_$][\w$]*)\s*;", "S=var;"),
        (rf"\b{st}\s*=\s*([^;]{{1,60}});", "S=<expr>;"),
    ]:
        found = re.findall(pat, code)
        print(f"  {desc:12} {found[:4]}")

    print("\n=== 所有给 a2Q 赋值的语句 ===")
    for mm in re.finditer(rf"\b{st}\s*=\s*([^;]{{1,70}});", code):
        print("   ", mm.group(1)[:70])

    print("\n=== case 标签列表（前 20） ===")
    print(sorted(b.cases.keys())[:20])
    break
