import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf
import html

# 一层的 html.unescape 会把 &#x6f; 变成 o，所以必须阻止它在第一轮解开命中串
for depth in (1, 2, 3, 4):
    p = "&#x6f;nerror&#x3d;alert(1)"
    for _ in range(depth):
        p = p.replace("&", "&amp;")
    d = html.unescape(p)
    print(f"depth={depth} blocked={waf.waf_xss(p)} first_unescape={d[:40]!r}")
