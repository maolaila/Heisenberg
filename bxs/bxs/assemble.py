"""拼装：把落回的三片按拓扑序合进 tree/（设计 04 §3）。

第 0 版（A 模式、无交叉依赖）：tree = base 的只读副本 + 一个 impl.py，
impl.py 只做 import 与编排，不含任何业务逻辑（逻辑全在 three slices 里）。

拼装期不做决策；冲突即报错。
"""

from __future__ import annotations

import shutil
from pathlib import Path

from .split import Plan

IMPL = '''"""Assembled facade. Pure wiring, no logic."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

{a_import}
{b_import}
{c_import}

_seen = a_dedup._seen


def run_once(session, event, out, now, t_star):
    if not b_thresh.after(now, t_star):
        return None
    before = len(out)
    a_dedup.emit(session, event, out)
    if len(out) == before:
        return None
    return c_payload.payload(event)
'''


def assemble(job_root: str | Path, plan: Plan) -> Path:
    root = Path(job_root)
    tree = root / "tree"
    if tree.exists():
        shutil.rmtree(tree)
    tree.mkdir(parents=True)
    for f in sorted((root / "base").glob("*.py")):
        shutil.copy2(f, tree / f.name)

    (tree / "impl.py").write_text(
        IMPL.format(
            a_import="import a_dedup",
            b_import="import b_thresh",
            c_import="import c_payload",
        ),
        encoding="utf-8",
    )
    return tree
