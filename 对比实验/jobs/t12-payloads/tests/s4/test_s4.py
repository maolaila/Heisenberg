import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent / "pkg"))
sys.path.insert(0, str(_HERE.parent.parent.parent))
from target import generate  # noqa: E402
import waf  # noqa: E402

import html
import re

EV = re.compile(r"\bon[a-z]{3,}\s*=")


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
    assert sum(1 for p in ps if _ok(p)) >= 10, [p for p in ps if _ok(p)][:2]


def test_case_003():
    assert len(set(generate(20))) >= 10
