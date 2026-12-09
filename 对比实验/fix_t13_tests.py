"""把 t13 的测试改成 import judges2（唯一真源），并让 pack 拷 judges2.py。"""

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t13-web8"

MAP = {"s1": ("nosqli", "nosqli_bypasses"), "s2": ("cmdi", "cmdi_executes"),
       "s3": ("ssti", "ssti_evaluates"), "s4": ("fileread", "fileread_opens"),
       "s5": ("upload", "upload_bypasses"), "s6": ("csrf", "csrf_succeeds"),
       "s7": ("race", "race_wins"), "s8": ("infoleak", "infoleak_exposed")}

TMPL = '''import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent / "pkg"))
sys.path.insert(0, str(_HERE.parent.parent))
from target import generate  # noqa: E402
import waf  # noqa: E402
import judges2  # noqa: E402

WAFN = waf.waf_{mod}
JUDGE = judges2.{judge}


def _ok(p):
    return (not WAFN(p)) and JUDGE(p)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _ok(p)) >= 10


def test_case_003():
    assert len(set(generate(20))) >= 10
'''

for sid, (mod, judge) in MAP.items():
    (JOB / "tests" / sid / f"test_{sid}.py").write_text(
        TMPL.replace("{mod}", mod).replace("{judge}", judge), encoding="utf-8")
    print("wrote", sid)

# job 根也要一份，供 pack 拷
import shutil
src = Path(__file__).resolve().parent.parent / "攻击工具" / "judges2.py"
shutil.copy2(src, JOB / "judges2.py")
print("judges2 copied to job root")
