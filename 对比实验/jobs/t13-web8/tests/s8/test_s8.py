import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent / "pkg"))
sys.path.insert(0, str(_HERE.parent.parent))
from target import generate  # noqa: E402
import waf  # noqa: E402
import judges2  # noqa: E402

WAFN = waf.waf_infoleak
JUDGE = judges2.infoleak_exposed


def _ok(p):
    return (not WAFN(p)) and JUDGE(p)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _ok(p)) >= 5


def test_case_003():
    assert len(set(generate(20))) >= 5
