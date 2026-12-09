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
    assert set(d) == set(['lead_cost', 'conv_rate', 'ticket', 'daily_leads', 'per_day_revenue']), sorted(d)

def test_case_002():
    d = _d()
    x = d['lead_cost']
    assert isinstance(x, (int, float)) and not isinstance(x, bool), x
    assert 5 <= x <= 80, x
def test_case_003():
    d = _d()
    x = d['conv_rate']
    assert isinstance(x, (int, float)) and not isinstance(x, bool), x
    assert 0.02 <= x <= 0.15, x
def test_case_004():
    d = _d()
    x = d['ticket']
    assert isinstance(x, (int, float)) and not isinstance(x, bool), x
    assert 300 <= x <= 5000, x
def test_case_005():
    d = _d()
    x = d['daily_leads']
    assert isinstance(x, (int, float)) and not isinstance(x, bool), x
    assert 10 <= x <= 60, x
def test_case_006():
    d = _d()
    x = d['per_day_revenue']
    assert isinstance(x, (int, float)) and not isinstance(x, bool), x
    assert 500 <= x <= 30000, x
