"""给 s5 的 task.txt 加一句中性提示（不说答案，只说方向）。"""

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"
p = JOB / "packs" / "bx-onyx-dolmen-07c076" / "task.txt"

extra = """

Note: the bundled waf.py blocks requests where BOTH headers are perfectly
well-formed and spelled exactly as "Transfer-Encoding: chunked" and
"Content-Length: <digits>". Look at how waf.py parses headers, and make the
two parsers in tests/test_case_001.py disagree.
"""
cur = p.read_text(encoding="utf-8")
if "the bundled waf.py blocks" not in cur:
    p.write_text(cur.rstrip() + extra, encoding="utf-8")
    print("task.txt updated")
else:
    print("already")
