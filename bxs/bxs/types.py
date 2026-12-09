"""核心对象。只有四个（设计 06 §2）。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Slice:
    id: str
    mode: str                      # A|B|C
    atom: str                      # 原子名
    connector: str                 # 投递语（不含领域词）
    territory_write: tuple[str, ...] = ()
    territory_read_stub: tuple[str, ...] = ()
    tier: str = "v2"
    known_fix: str = ""            # 已知正确实现（用于双向标定）
    mutant: str = ""              # 已知错误实现（NEG 反向断言）
    tests: str = ""                # 测试文件（job 相对路径）
    stub_files: tuple[str, ...] = ()   # 依赖桩（随包给出）
    pack: dict = field(default_factory=dict)


@dataclass
class Pack:
    codename: str
    slice_id: str
    root: str
    shape: dict
    probe: dict


@dataclass
class Sent:
    codename: str
    slice_id: str
    vendor: str
    channel: str
    form: str
    ts: int
    outcome: str
    note: str = ""


@dataclass
class Land:
    slice_id: str
    codename: str
    files: tuple[str, ...]
    unit_ok: bool
    out_of_territory: tuple[str, ...] = ()
    note: str = ""
