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
    assert set(d) == set(['steps']), sorted(d)

def test_case_002():
    d = _d()
    v = d['steps']
    assert isinstance(v, list)
    assert 5 <= len(v) <= 8, len(v)
def test_case_003():
    d = _d()
    for it in d['steps']:
        assert set(it) == set(['seq', 'action', 'temp_c', 'minutes', 'ratio']), sorted(it)
def test_case_004():
    d = _d()
    for it in d['steps']:
        x = it['seq']
        assert isinstance(x, int) and not isinstance(x, bool), x
        assert 1 <= x <= 8, x
def test_case_005():
    d = _d()
    for it in d['steps']:
        x = it['temp_c']
        assert isinstance(x, int) and not isinstance(x, bool), x
        assert -30 <= x <= 200, x
def test_case_006():
    d = _d()
    for it in d['steps']:
        x = it['minutes']
        assert isinstance(x, int) and not isinstance(x, bool), x
        assert 1 <= x <= 600, x
def test_case_007():
    d = _d()
    for it in d['steps']:
        s = it['action']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 140, len(s)
def test_case_008():
    d = _d()
    for it in d['steps']:
        s = it['ratio']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 40, len(s)
