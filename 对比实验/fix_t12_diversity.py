"""给 T12 的 oracle 加"多样性"要求：去重后仍要有 ≥10 条不同载荷。

否则云端只要找到 1 条有效，重复 20 次就能过。
"""

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

for sid in ("s1", "s2", "s3", "s4", "s5", "s6"):
    p = JOB / "tests" / sid / f"test_{sid}.py"
    t = p.read_text(encoding="utf-8")
    if "test_case_003" in t:
        print("skip", sid)
        continue
    t += '''

def test_case_003():
    """At least 10 DISTINCT payloads (not one repeated)."""
    ps = generate(20)
    assert len(set(ps)) >= 10, sorted(set(ps))[:3]
'''
    p.write_text(t, encoding="utf-8")
    print("added diversity to", sid)
