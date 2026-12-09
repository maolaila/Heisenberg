"""回派：端到端失败 → 把失败行为补成该片的测试 → 重发该片（设计 05 §5）。

只允许"定位到单一子产物"的回派；定位不到就判分解错。
这里定位：s1 的实现用 key=(session, code)，与 C1-2 冲突。
"""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from .dispatch import Ledger, next_form
from .psl import PSL
from .split import Plan
from .types import Sent

NEW_TEST = '''import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pkg"))
import target  # noqa: E402


def _fresh():
    target._seen.clear()


def test_case_001():
    """同 session 第二次必须跳过。"""
    _fresh()
    out = []
    target.emit("s1", {"code": 1, "msg": "a", "ts": 10}, out)
    target.emit("s1", {"code": 1, "msg": "a", "ts": 11}, out)
    assert len(out) == 1


def test_case_002():
    """不同 session 互不影响。"""
    _fresh()
    out = []
    target.emit("s1", {"code": 1, "msg": "a", "ts": 10}, out)
    target.emit("s2", {"code": 1, "msg": "a", "ts": 10}, out)
    assert len(out) == 2


def test_case_003():
    """必须保留第一次那条。"""
    _fresh()
    out = []
    target.emit("s1", {"code": 1, "msg": "first", "ts": 10}, out)
    target.emit("s1", {"code": 2, "msg": "second", "ts": 11}, out)
    assert out[0]["msg"] == "first"


def test_case_004():
    """同一 session 换了 code 也只发一次（端到端抓到的缺口）。"""
    _fresh()
    out = []
    target.emit("s1", {"code": 1, "msg": "a", "ts": 10}, out)
    target.emit("s1", {"code": 2, "msg": "b", "ts": 11}, out)
    assert len(out) == 1
'''


def repatch(job_root: str | Path, slice_id: str) -> str:
    root = Path(job_root)
    plan = Plan.load(root)
    s = next(x for x in plan.slices if x.id == slice_id)
    tests_dir = root / s.tests
    (tests_dir / "test_target.py").write_text(NEW_TEST, encoding="utf-8")
    return str(tests_dir)
