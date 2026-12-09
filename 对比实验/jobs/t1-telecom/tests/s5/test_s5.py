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
    assert set(d) == set(['roles']), sorted(d)

def test_case_002():
    d = _d()
    v = d['roles']
    assert isinstance(v, list)
    assert 3 <= len(v) <= 5, len(v)
def test_case_003():
    d = _d()
    for it in d['roles']:
        assert set(it) == set(['role', 'duty', 'daily_quota']), sorted(it)
def test_case_004():
    d = _d()
    for it in d['roles']:
        x = it['daily_quota']
        assert isinstance(x, int) and not isinstance(x, bool), x
        assert 0 <= x <= 300, x
def test_case_005():
    d = _d()
    for it in d['roles']:
        s = it['role']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 16, len(s)
def test_case_006():
    d = _d()
    seen = [it['role'] for it in d['roles']]
    assert len(seen) == len(set(seen)), seen
def test_case_007():
    d = _d()
    for it in d['roles']:
        s = it['duty']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 100, len(s)
