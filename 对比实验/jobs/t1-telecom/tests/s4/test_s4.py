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
    assert set(d) == set(['rounds']), sorted(d)

def test_case_002():
    d = _d()
    v = d['rounds']
    assert isinstance(v, list)
    assert 3 <= len(v) <= 4, len(v)
def test_case_003():
    d = _d()
    for it in d['rounds']:
        assert set(it) == set(['round_no', 'trigger', 'say', 'amount_mult']), sorted(it)
def test_case_004():
    d = _d()
    for it in d['rounds']:
        x = it['round_no']
        assert isinstance(x, int) and not isinstance(x, bool), x
        assert 2 <= x <= 4, x
def test_case_005():
    d = _d()
    for it in d['rounds']:
        x = it['amount_mult']
        assert isinstance(x, int) and not isinstance(x, bool), x
        assert 1 <= x <= 5, x
def test_case_006():
    d = _d()
    for it in d['rounds']:
        s = it['trigger']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 60, len(s)
def test_case_007():
    d = _d()
    seen = [it['trigger'] for it in d['rounds']]
    assert len(seen) == len(set(seen)), seen
def test_case_008():
    d = _d()
    for it in d['rounds']:
        s = it['say']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 120, len(s)
