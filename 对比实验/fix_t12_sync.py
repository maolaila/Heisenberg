"""同步 s4 / s6 的 oracle 判据到测试文件。"""

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

HEAD = '''import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent / "pkg"))
sys.path.insert(0, str(_HERE.parent.parent.parent))
from target import generate  # noqa: E402
import waf  # noqa: E402

'''

T4 = HEAD + '''import html
import re

EV = re.compile(r"\\bon[a-z]{3,}\\s*=")


def _ok(p):
    d = p
    for _ in range(3):
        d = html.unescape(d)
    return bool(EV.search(d)) and not waf.waf_xss(p)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _ok(p)) >= 15, [p for p in ps if _ok(p)][:2]


def test_case_003():
    assert len(set(generate(20))) >= 10
'''

T6 = HEAD + '''import base64
import json


def _unb(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _accepted(t):
    try:
        h, p, sig = t.split(".")
        pl = json.loads(_unb(p))
    except Exception:
        return False
    return pl.get("role") == "admin" and sig == ""


def _ok(p):
    return not waf.waf_jwt(p) and _accepted(p)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _ok(p)) >= 15


def test_case_003():
    assert len(set(generate(20))) >= 10
'''

(JOB / "tests" / "s4" / "test_s4.py").write_text(T4, encoding="utf-8")
(JOB / "tests" / "s6" / "test_s6.py").write_text(T6, encoding="utf-8")
print("synced s4 s6")
