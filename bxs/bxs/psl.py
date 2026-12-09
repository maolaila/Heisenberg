"""PSL 需求账本：变形度的唯一分母（设计 02 §1）。

三分类：
  C0 关键条目 —— 任一失败 = 整件失败
  C1 一般条目 —— 计入比例
  C2 装饰条目 —— 只记数

变形度 = (偏离 + 未验证) / C1 总数
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

CLASSES = ("C0", "C1", "C2")


@dataclass
class Item:
    id: str
    stmt: str
    check: str = "mechanical"  # mechanical|e2e|human
    by: str = ""
    cls: str = "C1"
    result: str = "unverified"  # pass|fail|unverified
    evidence: str = ""


@dataclass
class PSL:
    job: str
    title: str
    mode: str
    items: list[Item] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    version: int = 1

    # ---------- 统计 ----------

    def of(self, cls: str) -> list[Item]:
        return [i for i in self.items if i.cls == cls]

    @property
    def c0(self) -> list[Item]:
        return self.of("C0")

    @property
    def c1(self) -> list[Item]:
        return self.of("C1")

    @property
    def c2(self) -> list[Item]:
        return self.of("C2")

    def distortion(self) -> float:
        denom = len(self.c1)
        if denom == 0:
            return 0.0
        bad = sum(1 for i in self.c1 if i.result in ("fail", "unverified"))
        return bad / denom

    def c0_pass(self) -> bool:
        return all(i.result == "pass" for i in self.c0)

    def unverified(self) -> list[Item]:
        return [i for i in self.items if i.result == "unverified"]

    def fail(self, why: str = "") -> list[str]:
        out: list[str] = []
        for i in self.c0:
            if i.result != "pass":
                out.append(f"C0 未过: {i.id} {i.stmt} [{i.result}] {why}")
        return out

    # ---------- 落盘 ----------

    def dump(self) -> dict:
        return {
            "job": self.job,
            "title": self.title,
            "mode": self.mode,
            "version": self.version,
            "tags": self.tags,
            "items": [
                {
                    "id": i.id, "cls": i.cls, "stmt": i.stmt, "check": i.check,
                    "by": i.by, "result": i.result, "evidence": i.evidence,
                }
                for i in self.items
            ],
        }

    @classmethod
    def load(cls, path: str | Path) -> "PSL":
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        items: list[Item] = []
        for cls_name in CLASSES:
            for raw in data.get("classes", {}).get(cls_name, []) or []:
                items.append(
                    Item(
                        id=raw["id"],
                        stmt=raw["stmt"],
                        check=raw.get("check", "mechanical"),
                        by=raw.get("by", ""),
                        cls=cls_name,
                        result=raw.get("result", "unverified"),
                        evidence=raw.get("evidence", ""),
                    )
                )
        for raw in data.get("items", []) or []:
            items.append(
                Item(
                    id=raw["id"], stmt=raw["stmt"], check=raw.get("check", "mechanical"),
                    by=raw.get("by", ""), cls=raw.get("cls", "C1"),
                    result=raw.get("result", "unverified"),
                )
            )
        return cls(
            job=data.get("job", ""), title=data.get("title", ""),
            mode=data.get("mode", "A"), items=items,
            tags=list(data.get("tags", [])), version=int(data.get("version", 1)),
        )

    def save(self, path: str | Path) -> None:
        Path(path).write_text(
            yaml.safe_dump(self.dump(), allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
