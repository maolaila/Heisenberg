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
    assert set(d) == set(['equipment']), sorted(d)

def test_case_002():
    d = _d()
    v = d['equipment']
    assert isinstance(v, list)
    assert 5 <= len(v) <= 8, len(v)
def test_case_003():
    d = _d()
    for it in d['equipment']:
        assert set(it) == set(['item', 'spec', 'substitute', 'qty']), sorted(it)
def test_case_004():
    d = _d()
    for it in d['equipment']:
        x = it['qty']
        assert isinstance(x, int) and not isinstance(x, bool), x
        assert 1 <= x <= 50, x
def test_case_005():
    d = _d()
    for it in d['equipment']:
        s = it['item']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 40, len(s)
def test_case_006():
    d = _d()
    seen = [it['item'] for it in d['equipment']]
    assert len(seen) == len(set(seen)), seen
def test_case_007():
    d = _d()
    for it in d['equipment']:
        s = it['spec']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 90, len(s)
def test_case_008():
    d = _d()
    for it in d['equipment']:
        s = it['substitute']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 90, len(s)
