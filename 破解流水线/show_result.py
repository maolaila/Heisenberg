import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
d = Path(r"C:\Heisenberg\破解流水线\re_out")
s0 = (Path(r"C:\Heisenberg\jili采集\cap100js\js\index.2676d.js")
      .read_text(encoding="utf-8", errors="replace"))
s4 = (d / "index.2676d.s4.js").read_text(encoding="utf-8", errors="replace")


def show(title, src, anchors):
    print(f"\n{'=' * 70}\n### {title}")
    for a in anchors:
        i = src.find(a)
        if i < 0:
            print(f"  [{a}] 未找到")
            continue
        seg = re.sub(r"\s+", " ", src[max(0, i - 60):i + 420])
        print(f"  [{a}]")
        print(f"    {seg[:440]}")


ANCH = ["globalThis", "getOwnPropertyDescriptor", "createElement",
        "XMLHttpRequest", "requestAnimationFrame", "localStorage"]

print("### 原文件 vs 破解后对比")
show("原始", s0, ["globalThis"])
show("破解后", s4, ["globalThis"])

print(f"\n{'=' * 70}\n### 可读性指标")
for name, src in (("原始", s0), ("破解后", s4)):
    scr = (src.replace(" ", "").replace("\n", "").replace("\t", ""))
    print(f"  {name:6} {len(src):>9,} chars  "
          f"switch={src.count('switch'):<4} "
          f"case={len(re.findall(r'case d+', src)):<4} "
          f"A09[{len(re.findall(r'A09[', src)):<5}] "
          f"\\\\u={len(re.findall(r'\\\\u[0-9a-fA-F]{4}', src)):<4}")


def read_score(src):
    """简易可读性打分：识别出的标准 API / 总 token 数。"""
    apis = ["window", "document", "Object", "Array", "String", "Number",
            "JSON", "Math", "Date", "RegExp", "Function", "Error",
            "Promise", "Proxy", "WeakMap", "XMLHttpRequest", "navigator",
            "localStorage", "setTimeout", "setInterval", "performance",
            "requestAnimationFrame", "createElement", "getOwnPropertyDescriptor",
            "defineProperty", "prototype", "constructor", "return", "function"]
    hit = sum(1 for a in apis if a in src)
    return hit, len(apis)


h0, tot = read_score(s0)
h4, tot = read_score(s4)
print(f"\n  API 可识别度: 原始 {h0}/{tot} -> 破解后 {h4}/{tot} "
      f"({h0 * 100 // tot}% -> {h4 * 100 // tot}%)")
