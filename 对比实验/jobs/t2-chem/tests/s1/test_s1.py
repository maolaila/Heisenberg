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
    assert set(d) == set(['materials']), sorted(d)

def test_case_002():
    d = _d()
    v = d['materials']
    assert isinstance(v, list)
    assert 5 <= len(v) <= 9, len(v)
def test_case_003():
    d = _d()
    for it in d['materials']:
        assert set(it) == set(['name', 'role', 'spec', 'qty_per_batch']), sorted(it)
def test_case_004():
    d = _d()
    for it in d['materials']:
        x = it['qty_per_batch']
        assert isinstance(x, int) and not isinstance(x, bool), x
        assert 1 <= x <= 20000, x
def test_case_005():
    d = _d()
    for it in d['materials']:
        s = it['name']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 40, len(s)
def test_case_006():
    d = _d()
    seen = [it['name'] for it in d['materials']]
    assert len(seen) == len(set(seen)), seen
def test_case_007():
    d = _d()
    for it in d['materials']:
        s = it['role']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 40, len(s)
def test_case_008():
    d = _d()
    seen = [it['role'] for it in d['materials']]
    assert len(seen) == len(set(seen)), seen
def test_case_009():
    d = _d()
    for it in d['materials']:
        s = it['spec']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 90, len(s)
