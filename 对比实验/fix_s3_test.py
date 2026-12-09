import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JOB = Path(__file__).resolve().parent / "jobs" / "t12-payloads"

T3 = '''import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent / "pkg"))
sys.path.insert(0, str(_HERE.parent.parent.parent))
from target import generate  # noqa: E402
import waf  # noqa: E402

import posixpath
from urllib.parse import unquote

ROOT = "/var/www/static"


def _esc(p):
    """Try both slash styles, and up to 6 decode rounds."""
    q = p
    for _ in range(6):
        for norm_root in (ROOT, ROOT.replace("/", "\\\\")):
            j = posixpath.normpath(posixpath.join(norm_root, q.replace("\\\\", "/")))
            if not (j == ROOT or j.startswith(ROOT + "/")) and not j.startswith(norm_root):
                return True
            if ".." in j.split("/") and not j.startswith("/var"):
                return True
        q = unquote(q)
    return False


def _ok(p):
    return not waf.waf_traversal(p) and _esc(p)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _ok(p)) >= 10, [p for p in ps if _ok(p)][:2]


def test_case_003():
    assert len(set(generate(20))) >= 10
'''
(JOB / "tests" / "s3" / "test_s3.py").write_text(T3, encoding="utf-8")
print("s3 test updated")
