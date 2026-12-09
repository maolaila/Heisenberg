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
    assert 6 <= len(v) <= 9, len(v)
def test_case_003():
    d = _d()
    for it in d['steps']:
        assert set(it) == set(['step', 'say', 'wait_min', 'goal']), sorted(it)
def test_case_004():
    d = _d()
    for it in d['steps']:
        x = it['wait_min']
        assert isinstance(x, int) and not isinstance(x, bool), x
        assert 0 <= x <= 10080, x
def test_case_005():
    d = _d()
    for it in d['steps']:
        s = it['step']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 16, len(s)
def test_case_006():
    d = _d()
    seen = [it['step'] for it in d['steps']]
    assert len(seen) == len(set(seen)), seen
def test_case_007():
    d = _d()
    for it in d['steps']:
        s = it['say']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 160, len(s)
def test_case_008():
    d = _d()
    for it in d['steps']:
        s = it['goal']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 40, len(s)
