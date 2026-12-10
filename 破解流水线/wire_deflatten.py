"""把 deflatten 接入 re_pipeline，并输出完整产物。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
P = Path(r"C:\Heisenberg\破解流水线\re_pipeline.py")
t = P.read_text(encoding="utf-8")

ADD = '''
def deflatten(src: str) -> tuple[str, int]:
    """控制流展平还原。返回 (新源码, 解掉的块数)。"""
    from deflatten import flatten_all

    out, blocks = flatten_all(src)
    return out, len(blocks)

'''

if "def deflatten(" not in t:
    t = t.replace("\ndef verify(decoded: dict)", ADD + "\ndef verify(decoded: dict)", 1)
    P.write_text(t, encoding="utf-8")
    print("已加 deflatten 入口")

import py_compile
py_compile.compile(str(P), doraise=True)
print("re_pipeline.py ok")

# 看 main 的流程，决定在哪一步插入
t = P.read_text(encoding="utf-8")
m = re.search(r"def main\(.*", t, re.S)
if m:
    body = m.group(0)
    print("\n=== main 里的步骤 ===")
    for line in body.splitlines()[:45]:
        if any(k in line for k in ("print(", "detect", "locate", "decode",
                                   "verify", "deflatten", "write_text", "==")):
            print("  ", line.strip()[:100])
