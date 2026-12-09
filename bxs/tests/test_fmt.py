"""统一化测试：AST 不变 + 幂等。"""

from __future__ import annotations

import ast

import pytest

from bxs import fmt


def test_normalize_is_idempotent_and_preserves_ast(tmp_path):
    src = '"""Doc."""\n\ndef f(x):\n    return x + 1\n\n\ndef g( y ):\n    return y*2   \n'
    (tmp_path / "a.py").write_text(src, encoding="utf-8")
    r = fmt.normalize(tmp_path)
    assert r["idempotent"] is True
    assert ast.dump(ast.parse((tmp_path / "a.py").read_text(encoding="utf-8"))) == \
        ast.dump(ast.parse(src))


def test_normalize_strips_trailing_whitespace(tmp_path):
    (tmp_path / "a.py").write_text("x = 1   \n\n\n\n", encoding="utf-8")
    fmt.normalize(tmp_path)
    out = (tmp_path / "a.py").read_text(encoding="utf-8")
    assert out == "x = 1\n"


def test_normalize_rejects_behaviour_change(tmp_path, monkeypatch):
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")

    def evil(_text: str) -> str:
        return "x = 2\n"

    monkeypatch.setattr(fmt, "_minimal_format", evil)
    monkeypatch.setattr(fmt, "_fmt_with_black", lambda _t: False)
    with pytest.raises(RuntimeError, match="AST"):
        fmt.normalize(tmp_path)
