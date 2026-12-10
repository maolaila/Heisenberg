"""落回：五步校验 + 回名（设计 04 §1）。"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
from pathlib import Path

from .split import Plan
from .types import Land, Slice

PKG_PREFIX = "util/"
TEST_PREFIX = "verify/"
RUNNER_NAME = "entry.py"


class LandError(RuntimeError):
    pass


def norm_py(text: str) -> str:
    text = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", "", text)
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return re.sub(r"\s+", " ", text).strip()
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            n.name = "f"
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            n.value = "s"
    return ast.dump(tree, include_attributes=False)


def unit_hash(text: str) -> str:
    return hashlib.sha256(norm_py(text).encode()).hexdigest()


def land(job_root: str | Path, plan: Plan, s: Slice, pack_dir: str | Path,
         returned: dict[str, str]) -> Land:
    root, pdir = Path(job_root), Path(pack_dir)
    contract = json.loads((pdir / "contract.json").read_text(encoding="utf-8"))
    allowed = set(contract.get("files", []))
    mapping: dict[str, str] = dict(s.pack.get("map", {}) or {})
    if not mapping:
        raise LandError(f"{s.id}: 缺 pack.map")

    def _bare(p: str) -> str:
        return p[len(PKG_PREFIX):] if p.startswith(PKG_PREFIX) else p

    oot: list[str] = []
    written: list[str] = []
    for rel, content in returned.items():
        rel = rel.replace("\\", "/")
        if rel.startswith(TEST_PREFIX):
            base = (pdir / rel).read_text(encoding="utf-8") if (pdir / rel).exists() else ""
            if content != base:
                oot.append(rel + " (改了测试)")
            continue
        if rel in (RUNNER_NAME, "task.txt", "contract.json", "conftest.py"):
            if (pdir / rel).exists() and content != (pdir / rel).read_text(encoding="utf-8"):
                oot.append(rel + " (改了基础设施)")
            continue
        key = _bare(rel)
        if key not in allowed and rel not in allowed:
            oot.append(rel)
            continue
        true_rel = mapping.get(key) or mapping.get(rel)
        if true_rel is None:
            oot.append(rel + " (不在 map)")
            continue
        dst = root / true_rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write(dst, content)
        if unit_hash(dst.read_text(encoding="utf-8")) != unit_hash(content):
            oot.append(rel + " (hash 不自洽)")
            continue
        written.append(true_rel)

    return Land(slice_id=s.id, codename=pdir.name, files=tuple(written),
                unit_ok=not oot, out_of_territory=tuple(oot))


def _atomic_write(p: Path, text: str) -> None:
    tmp = p.with_name(p.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)
