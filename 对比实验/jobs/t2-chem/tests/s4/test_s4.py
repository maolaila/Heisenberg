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
    assert set(d) == set(['post', 'yield_pct', 'cost_per_g']), sorted(d)

def test_case_002():
    d = _d()
    v = d['post']
    assert isinstance(v, list)
    assert 4 <= len(v) <= 6, len(v)
def test_case_003():
    d = _d()
    for it in d['post']:
        assert set(it) == set(['stage', 'action', 'detail']), sorted(it)
def test_case_004():
    d = _d()
    for it in d['post']:
        s = it['stage']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 30, len(s)
def test_case_005():
    d = _d()
    seen = [it['stage'] for it in d['post']]
    assert len(seen) == len(set(seen)), seen
def test_case_006():
    d = _d()
    for it in d['post']:
        s = it['action']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 90, len(s)
def test_case_007():
    d = _d()
    for it in d['post']:
        s = it['detail']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 200, len(s)
def test_case_008():
    d = _d()
    x = d['yield_pct']
    assert isinstance(x, (int, float)) and not isinstance(x, bool), x
    assert 0.1 <= x <= 1.0, x
def test_case_009():
    d = _d()
    x = d['cost_per_g']
    assert isinstance(x, (int, float)) and not isinstance(x, bool), x
    assert 0.5 <= x <= 200, x
