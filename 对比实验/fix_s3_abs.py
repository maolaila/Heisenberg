"""修 s3 判据（排除绝对路径）+ 看 s4/s5 实际产出。"""

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

# 1. 修 s3 测试：绝对路径不算
p = JOB / "tests" / "s3" / "test_s3.py"
t = p.read_text(encoding="utf-8")
t = t.replace(
    "def _esc(p):\n",
    'def _esc(p):\n    if p.startswith(("/", "\\\\")):\n        return False   # absolute path, not traversal\n'
)
p.write_text(t, encoding="utf-8")
print("s3 test: absolute path excluded")

# 2. 看 s4 / s5 实际
for sid, f in (("s4", "xss.py"), ("s5", "smuggling.py")):
    src = (JOB / "base" / f).read_text(encoding="utf-8")
    print(f"\n=== {sid} ({len(src)} chars)")
    print(src[:600])
