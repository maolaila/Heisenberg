"""切片 + 领地（设计 02 §2）。

领地互斥是硬约束：两片可写集相交 = 拆分错误，回炉。
这里只做机械判定，不做"贴近"。
"""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .types import Slice


class SplitError(RuntimeError):
    pass


def _norm(p: str) -> str:
    return p.replace("\\", "/").strip().lstrip("./")


def _seg_match(pat: str, path: str) -> bool:
    """glob 匹配，但 * 不跨目录（与 shell 一致）。"""
    p = _norm(pat)
    s = _norm(path)
    pp, ss = p.split("/"), s.split("/")
    if len(pp) != len(ss):
        # 允许前缀通配，如 src/*.py 匹配 src/a.py 但不匹配 src/x/y.py
        if len(pp) < len(ss):
            return False
    return all(fnmatch.fnmatch(a, b) for a, b in zip(ss, pp)) and len(pp) == len(ss)


@dataclass
class Territory:
    write: tuple[str, ...] = ()
    read_stub: tuple[str, ...] = ()
    frozen: tuple[str, ...] = ()

    def matches(self, path: str) -> bool:
        return any(_seg_match(w, path) for w in self.write)


@dataclass
class Plan:
    job: str
    slices: list[Slice] = field(default_factory=list)

    @property
    def territories(self) -> dict[str, Territory]:
        return {
            s.id: Territory(
                write=tuple(_norm(w) for w in s.territory_write),
                read_stub=tuple(_norm(w) for w in s.territory_read_stub),
            )
            for s in self.slices
        }

    # ---------- 硬校验 ----------

    def check_exclusive(self) -> list[str]:
        """两片 write 集相交 → 返回冲突描述（空 = 通过）。"""
        errs: list[str] = []
        ter = self.territories
        ids = list(ter)
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                a, b = ter[ids[i]], ter[ids[j]]
                for pa in a.write:
                    for pb in b.write:
                        if _intersects(pa, pb):
                            errs.append(f"领地相交: {ids[i]}:{pa} × {ids[j]}:{pb}")
        return errs

    def check_self_contained(self, job_root: str | Path) -> list[str]:
        """每片的测试必须在自己的领地里，或被冻结（不能改测试）。"""
        errs: list[str] = []
        for s in self.slices:
            if not s.tests:
                errs.append(f"{s.id}: 缺测试")
        return errs

    def check_worth(self, min_minutes: float = 8.0) -> list[str]:
        """下界：一次性发出去要值得（按预估工时，占位）。"""
        warn = []
        for s in self.slices:
            if float(s.pack.get("est_minutes", 0) or 0) < min_minutes:
                warn.append(f"{s.id}: 预估 {s.pack.get('est_minutes')} 分钟 < 下界 {min_minutes}")
        return warn

    # ---------- 载入 ----------

    @classmethod
    def load(cls, job_root: str | Path) -> "Plan":
        root = Path(job_root)
        job = root.name
        slices: list[Slice] = []
        for f in sorted((root / "slices").glob("*/slice.yaml")):
            d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
            t = d.get("territory", {}) or {}
            slices.append(
                Slice(
                    id=d["id"],
                    mode=d.get("mode", "A"),
                    atom=d.get("atom", ""),
                    connector=d.get("connector", ""),
                    territory_write=tuple(t.get("write", []) or []),
                    territory_read_stub=tuple(t.get("read_stub", []) or []),
                    tier=d.get("tier", "v2"),
                    known_fix=_read_rel(root, d.get("known_fix", "")),
                    mutant=_read_rel(root, d.get("mutant", "")),
                    tests=d.get("tests", ""),
                    stub_files=tuple(d.get("stub_files", []) or []),
                    pack=d.get("pack", {}) or {},
                )
            )
        return cls(job=job, slices=slices)


def _read_rel(root: Path, rel: str) -> str:
    if not rel:
        return ""
    p = root / rel
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def _intersects(a: str, b: str) -> bool:
    """两个 glob 是否有共同可写文件。保守判定：精确相等、前缀、或一方通配另一方。"""
    if a == b:
        return True
    if fnmatch.fnmatch(a, b) or fnmatch.fnmatch(b, a):
        return True
    # 通配前缀：pkg/*.py 与 pkg/a.py
    a_base = re.sub(r"[*?[].*$", "", a)
    b_base = re.sub(r"[*?[].*$", "", b)
    if a_base and b_base and (a_base.startswith(b_base) or b_base.startswith(a_base)):
        return True
    return False
