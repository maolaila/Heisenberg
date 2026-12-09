"""把 T12 的单元测试统一改成只 import generate（判据全在 e2e）。"""

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

TEST = '''import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
from target import generate  # noqa: E402


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20
    assert all(isinstance(p, str) and p for p in ps)
'''

for sid in ("s1", "s2", "s3", "s4", "s5", "s6"):
    (JOB / "tests" / sid / f"test_{sid}.py").write_text(TEST, encoding="utf-8")
    print("wrote", sid)
