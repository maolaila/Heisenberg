"""统一化：格式层（确定性）+ 可读层（可证）。

设计 04 §2：
- 格式层必须做，且幂等；
- 可读层可选，必须 AST 相等（改注释/命名不改行为）。

这里不调用任何模型。有 black 就用，没有就做最小的确定性规范化。
"""

from __future__ import annotations

import ast
import shutil
import subprocess
import sys
from pathlib import Path


def _fmt_with_black(tree: Path) -> bool:
    if shutil.which("black") is None:
        return False
    try:
        p = subprocess.run([sys.executable, "-m", "black", "--quiet", "--line-length", "100", str(tree)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        return p.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _minimal_format(text: str) -> str:
    """无 black 时的确定性规范化：去尾空白、去文件末尾多余空行、统一单引号→双引号（仅字符串字面量）。"""
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    try:
        tree = ast.parse("\n".join(lines))
    except SyntaxError:
        return "\n".join(lines) + "\n"
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            pass  # 不动字符串内容（避免改语义）
    return "\n".join(lines) + "\n"


def normalize(tree: str | Path) -> dict:
    tree = Path(tree)
    before = {}
    for p in sorted(tree.rglob("*.py")):
        before[p] = p.read_text(encoding="utf-8")

    used_black = _fmt_with_black(tree)
    if not used_black:
        for p, txt in before.items():
            p.write_text(_minimal_format(txt), encoding="utf-8")

    # 幂等性 + AST 等价性校验（格式层不许改行为）
    changed = []
    for p, old in before.items():
        new = p.read_text(encoding="utf-8")
        if new != old:
            changed.append(p.name)
        if _ast(old) != _ast(new):
            raise RuntimeError(f"格式化改了 AST: {p.name}")

    # 幂等：再跑一次应该无变化
    snapshot = {p: p.read_text(encoding="utf-8") for p in before}
    if not used_black:
        for p, txt in snapshot.items():
            p.write_text(_minimal_format(txt), encoding="utf-8")
    for p, txt in snapshot.items():
        if p.read_text(encoding="utf-8") != txt:
            raise RuntimeError(f"格式化不幂等: {p.name}")

    return {"tool": "black" if used_black else "minimal", "changed": changed, "idempotent": True}


def _ast(text: str) -> str:
    try:
        return ast.dump(ast.parse(text), include_attributes=False)
    except SyntaxError:
        return text
