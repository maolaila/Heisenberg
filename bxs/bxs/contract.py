"""契约校验：删掉的用例 = 静默改验收标准（设计 05 §2）。

云端可以对文件做任何事，但**不能减少测试用例**。
没这条，它删掉测试就全绿了。
"""

from __future__ import annotations

import ast
import json
from pathlib import Path


class ContractError(RuntimeError):
    pass


def test_symbols(path: str | Path) -> set[str]:
    src = Path(path).read_text(encoding="utf-8")
    tree = ast.parse(src)
    return {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            and n.name.startswith("test_")}


def check_tests_intact(pack_dir: str | Path, returned: dict[str, str]) -> list[str]:
    """返回错误清单（空 = 通过）。"""
    pdir = Path(pack_dir)
    errs: list[str] = []
    for f in sorted((pdir / "verify").glob("*.py")):
        rel = f"verify/{f.name}"
        base = test_symbols(f)
        if rel in returned:
            new = returned[rel]
            tmp = pdir / "_ret.py"
            tmp.write_text(new, encoding="utf-8")
            try:
                got = test_symbols(tmp)
            finally:
                tmp.unlink(missing_ok=True)
            if base != got:
                errs.append(f"{rel}: 用例被改（{sorted(base - got)} 少 / {sorted(got - base)} 多）")
        # 断言数不能减少
        b = f.read_text(encoding="utf-8").count("assert ")
        n = (returned.get(rel) or "").count("assert ") if rel in returned else b
        if n < b:
            errs.append(f"{rel}: assert 减少 {b}→{n}")
    return errs
