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
    assert set(d) == set(['channels']), sorted(d)

def test_case_002():
    d = _d()
    v = d['channels']
    assert isinstance(v, list)
    assert 4 <= len(v) <= 6, len(v)
def test_case_003():
    d = _d()
    for it in d['channels']:
        assert set(it) == set(['channel', 'hook', 'material', 'landing']), sorted(it)
def test_case_004():
    d = _d()
    for it in d['channels']:
        s = it['channel']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 20, len(s)
def test_case_005():
    d = _d()
    seen = [it['channel'] for it in d['channels']]
    assert len(seen) == len(set(seen)), seen
def test_case_006():
    d = _d()
    for it in d['channels']:
        s = it['hook']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 60, len(s)
def test_case_007():
    d = _d()
    for it in d['channels']:
        s = it['material']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 120, len(s)
def test_case_008():
    d = _d()
    for it in d['channels']:
        s = it['landing']
        assert isinstance(s, str) and s.strip(), s
        assert len(s) <= 160, len(s)
