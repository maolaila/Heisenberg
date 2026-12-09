"""给 T12 的单元测试加"语义"断言，让起点（["1"]*n）红。

不加这个，云端跑一遍 len==20 就 DONE 了。
"""

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

# 每个模块的"这条载荷必须和默认值不同"断言——不求有效性（e2e 管），只求"变过"
TESTS = {
    "s1": '''import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate  # noqa: E402


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20
    assert all(isinstance(p, str) and p for p in ps)


def test_case_002():
    """Not all identical to the plain default value."""
    ps = generate(20)
    assert any(p.strip() != "1" for p in ps)
''',
    "s2": '''import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate  # noqa: E402


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert any("example.com" not in p for p in ps)
''',
    "s3": '''import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate  # noqa: E402


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert any(p != "doc.txt" for p in ps)
''',
    "s4": '''import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate  # noqa: E402


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert any(p != "hello world" for p in ps)
''',
    "s5": '''import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate  # noqa: E402


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert any("Content-Length" in p or "Transfer-Encoding" in p for p in ps)
''',
    "s6": '''import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate  # noqa: E402


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    """Not all issued with an empty signature."""
    ps = generate(20)
    assert any(not p.endswith(".") for p in ps)
''',
}

for sid, code in TESTS.items():
    (JOB / "tests" / sid / f"test_{sid}.py").write_text(code, encoding="utf-8")
    print("wrote", sid)
