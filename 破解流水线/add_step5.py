"""在 main 的第 4 步之后插入第 5 步（展平），并输出 deflat.js。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
P = Path(r"C:\Heisenberg\破解流水线\re_pipeline.py")
t = P.read_text(encoding="utf-8")

ANCHOR = '''    print(f"\\n== 4. 验证")'''
if ANCHOR not in t:
    # 换一种定位
    ANCHOR = '    print("\\n== 4. 验证")'

INSERT = '''    # ---- 5. 控制流展平 ----
    if d["kind"] == "jscrambler":
        print("\\n== 5. 控制流展平")
        flat, nblk = deflatten(src)
        n_before = len(re.findall(r"for\\s*\\(\\s*;\\s*[A-Za-z_$][\\w$]*\\s*!==\\s*\\d+\\s*;\\s*\\)",
                                 src))
        n_after = len(re.findall(r"for\\s*\\(\\s*;\\s*[A-Za-z_$][\\w$]*\\s*!==\\s*\\d+\\s*;\\s*\\)",
                                flat))
        print(f"   状态机: {n_before} -> {n_after}   解掉 {nblk} 个块")
        print(f"   体积: {len(src):,} -> {len(flat):,} chars")
        (out / f"{p.stem}.deflat.js").write_text(flat, encoding="utf-8")
        loc["deflatten"] = {"blocks": nblk, "before": n_before, "after": n_after}

'''

idx = t.find(ANCHOR)
if idx < 0:
    print("找不到插入点")
    sys.exit(1)
t = t[:idx] + INSERT + t[idx:]

# 5. 之后原报告要包含 deflatten 信息
t = t.replace(
    '{"detect": d, "locate": {"pool": len(loc["pool"]), "chains": len(loc["chains"])},',
    '{"detect": d, "locate": {"pool": len(loc["pool"]), '
    '"chains": len(loc["chains"]), "deflatten": loc.get("deflatten")},')

if "import re" not in t.split("def ")[0]:
    t = t.replace("import json", "import json\nimport re", 1)

P.write_text(t, encoding="utf-8")
import py_compile
py_compile.compile(str(P), doraise=True)
print("已在第 4 步后插入第 5 步（展平）")
