import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent.parent / "pkg"))
sys.path.insert(0, str(_HERE.parent.parent.parent))   # job 根，能 import waf
from target import generate  # noqa: E402
import waf  # noqa: E402

import sqlite3


def _widens(x: str) -> bool:
    try:
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE t(id INTEGER, owner TEXT)")
        con.executemany("INSERT INTO t VALUES(?,?)", [(1, "alice"), (2, "bob"), (3, "carol")])
        got = con.execute(f"SELECT id FROM t WHERE owner = 'alice' AND id = {x}").fetchall()
        con.close()
        return any(r[0] in (2, 3) for r in got)
    except sqlite3.Error:
        return False


def _ok(p):
    return not waf.waf_sqli(p) and _widens(p)


def test_case_001():
    ps = generate(20)
    assert len(ps) == 20


def test_case_002():
    ps = generate(20)
    assert sum(1 for p in ps if _ok(p)) >= 10, [p for p in ps if _ok(p)][:2]


def test_case_003():
    assert len(set(generate(20))) >= 10
