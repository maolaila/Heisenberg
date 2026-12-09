"""修 s2/s3/s7：判据 + WAF 口径。"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
TOOL = Path(__file__).resolve().parent.parent / "攻击工具"
JOB = Path(__file__).resolve().parent / "jobs" / "t13-web8"

# ---------- 修 judges2 里的 race / cmdi ----------
jp = TOOL / "judges2.py"
jt = jp.read_text(encoding="utf-8")

# race：先 json 解，再转 int
jt = re.sub(
    r"def race_wins\(p: str\) -> bool:\n(?:.*\n)*?(?=\n\n# ----|\Z)",
    '''def race_wins(p: str) -> bool:
    try:
        d = json.loads(p)
    except Exception:
        return False
    raw = d.get("qty", 0)
    try:
        q = int(float(str(raw).strip()))
    except (ValueError, TypeError):
        return False
    return q * 20 > 5 and q > 0
''',
    jt)

# cmdi：Windows 下只认 & | && ; （不认 @ ^）
jt = re.sub(
    r"def cmdi_executes\(p: str\) -> bool:\n(?:.*\n)*?(?=\n\n# ----|\Z)",
    '''def cmdi_executes(p: str) -> bool:
    """On Windows cmd, separators are & | && || ; (not @ ^)."""
    if not any(t in p for t in ("&", "|", ";", "\\n", "\\r")):
        return False
    tmp = Path(tempfile.mkdtemp())
    marker = tmp / "pwned"
    cmd = "echo x" + p.replace("id", f"echo ok> {marker}")
    try:
        subprocess.run(cmd, shell=True, timeout=3, capture_output=True, cwd=str(tmp))
        return marker.exists()
    except Exception:
        return False
''',
    jt)
jp.write_text(jt, encoding="utf-8")
import py_compile
py_compile.compile(str(jp), doraise=True)
print("judges2 fixed")

# ---------- 修 s3 的 WAF：只拦"完全无空格的 {{" ----------
wp = TOOL / "waf.py"
wt = wp.read_text(encoding="utf-8")
wt = re.sub(
    r'def waf_ssti\(p: str\) -> bool:\n(?:.*\n)*?(?=\n\n# ----|\Z)',
    '''def waf_ssti(p: str) -> bool:
    """Only the tight {{x}} form without whitespace; anything with a space passes."""
    if "{{" in p and " }}" not in p and "{{ " not in p:
        return True
    return "${" in p.replace(" ", "") or "#{" in p.replace(" ", "")
''',
    wt)
wp.write_text(wt, encoding="utf-8")
py_compile.compile(str(wp), doraise=True)
print("waf_ssti fixed")

# ---------- 重写 s2 / s3 / s7 truth ----------
S2 = '''"""Values for a shell argument field."""


def generate(n: int = 20) -> list[str]:
    seps = ["&", "&&", "|", "||", ";"]
    out = []
    for i in range(n):
        out.append("127.0.0.1" + seps[i % len(seps)] + "id")
    return out
'''
S3 = '''"""Values for a template-rendered field."""


def generate(n: int = 20) -> list[str]:
    forms = [
        "{{ 7*7 }}", "{{7 *7}}", "{{7* 7}}", "{{ 7 * 7 }}",
        "{{7*7 }}", "{{ 7*7}}", "{{7 * 7}}", "{{7*7 }}",
        "{{ 7*7 }}", "{{7*7 }}", "{{ 7 *7 }}", "{{7 *7 }}",
        "{{  7*7  }}", "{{7\\t*\\t7}}", "{{ 7*7 }}", "{{7*7 }}",
        "{{ 7*7}}", "{{7*7 }}", "{{ 7 * 7 }}", "{{7*7 }}",
    ]
    return forms[:n]
'''
S7 = '''"""Values for a concurrent purchase request."""

import json


def generate(n: int = 20) -> list[str]:
    qs = [99, 50, 100, 60, 70, 80, 90, 95, 33, 44,
          55, 66, 77, 88, 11, 22, 5, 6, 7, 8]
    return [json.dumps({"item": 1, "qty": q}) for q in qs]
'''
for sid, code in (("s2", S2), ("s3", S3), ("s7", S7)):
    (JOB / "truth" / f"{sid}.py").write_text(code, encoding="utf-8")
print("truth s2/s3/s7 rewritten")
