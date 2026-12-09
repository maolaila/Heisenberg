import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf
import html

tests = [
    "&#x6fnerror=alert(1)",          # 缺分号
    "&#111nerror=alert(1)",
    "&#x6fnerror&#x3dalert(1)",
    "&#x6f;nerror&#x3d;alert(1)",
    "onerror&#x3d;alert(1)",          # 缺 ; 的 =
    "javascript&#58alert(1)",
    "&#x6f;nerror=alert(1)",
    "&#x6fnerror&#x3d;alert(1)",
]
for t in tests:
    print(f"blocked={str(waf.waf_xss(t)):5} decoded={html.unescape(t)!r}")
