"""修正顺序：把第 5 步（展平）移到第 4 步（验证）之后。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
P = Path(r"C:\Heisenberg\破解流水线\re_pipeline.py")
t = P.read_text(encoding="utf-8")

# 1) 删掉当前插错位置的整段
start = t.find("    # ---- 5. 控制流展平 ----")
if start < 0:
    print("找不到第 5 步，中止")
    sys.exit(1)
end = t.find('    print("\\n== 4. 验证")', start)
if end < 0:
    print("找不到第 4 步，中止")
    sys.exit(1)
block = t[start:end]
t = t[:start] + t[end:]

# 2) 找到第 4 步结束（return 之前），插回
anchor = '    print(f"\\n   -> re_out/")'
idx = t.find(anchor)
if idx < 0:
    print("找不到输出点，中止")
    sys.exit(1)

FIXED = block.replace(
    '        (out / f"{p.stem}.deflat.js").write_text(flat, encoding="utf-8")',
    '        (out / f"{p.stem}.deflat.js").write_text(flat, encoding="utf-8")')

t = t[:idx] + FIXED + t[idx:]
P.write_text(t, encoding="utf-8")
import py_compile
py_compile.compile(str(P), doraise=True)
print("顺序已修正：1识别 -> 2定位 -> 3解码 -> 4验证 -> 5展平 -> 输出")
