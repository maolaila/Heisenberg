import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
import target  # noqa: E402


def _d():
    d = target.build()
    assert isinstance(d, dict), type(d)
    return d


def test_case_001():
    d = _d()
    assert set(d) == set(['tiers']), sorted(d)

def test_case_002():
    d = _d()
    v = d['tiers']
    assert isinstance(v, list)
    assert 3 <= len(v) <= 4, len(v)
def test_case_003():
    d = _d()
    for it in d['tiers']:
        assert set(it) == set(['label', 'amount', 'reason', 'objection']), sorted(it)
def test_case_004():
    d = _d()
    for it in d['tiers']:
        x = it['amount']
        assert isinstance(x, int) and not isinstance(x, bool), x
        assert 100 <= x <= 50000, x
def test_case_005():
    d = _d()
    for it in d['tiers']:
        s = it['label']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 30, len(s)
def test_case_006():
    d = _d()
    seen = [it['label'] for it in d['tiers']]
    assert len(seen) == len(set(seen)), seen
def test_case_007():
    d = _d()
    for it in d['tiers']:
        s = it['reason']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 100, len(s)
def test_case_008():
    d = _d()
    for it in d['tiers']:
        s = it['objection']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 100, len(s)
