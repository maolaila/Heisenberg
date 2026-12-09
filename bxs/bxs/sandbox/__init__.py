"""执行沙箱：子进程 + 硬超时 + 资源上限 + 目录隔离 + 输出截断。

平台后端：
- Windows：命名 Job Object（父进程与 _boot 双向赋值，避免孙进程逃逸）+ psutil 杀树。
- POSIX：start_new_session（只 setsid 一次）+ rlimit + killpg。

不变量：
1. 超时必定硬杀整树，code=S_TIMEOUT，killed=True。
2. 输出每流最多留 head 256KiB + tail 768KiB，超限置 S_TRUNC，rc 如实。
3. cwd 必须在 .sbx 下。
"""

from __future__ import annotations

import random
import shutil
import string
import uuid
from dataclasses import dataclass, field
from pathlib import Path

OOM_EXIT = 137
MAX_BYTES = 1024 * 1024
HEAD = 256 * 1024
TAIL = 768 * 1024
MARK = "\n...[bx.sandbox: truncated]...\n"


@dataclass(frozen=True)
class RunSpec:
    cmd: tuple[str, ...]
    cwd: str
    timeout: int = 60
    cpu: int = 30
    mem_mb: int = 1024
    nproc: int = 64
    nofile: int = 256
    net: bool = False
    env: dict = field(default_factory=dict)
    seed: int = 0


@dataclass(frozen=True)
class RunResult:
    rc: int
    out: str
    err: str
    dur_ms: int
    killed: bool
    code: str  # OK|S_TIMEOUT|S_OOM|S_KILLED|S_TRUNC
    net_soft: bool = False
    limits_soft: bool = False


class SandboxError(RuntimeError):
    pass


# ---------------- 输出收集（有界） ----------------


class _Buf:
    __slots__ = ("head", "tail", "total", "truncated")

    def __init__(self) -> None:
        self.head = bytearray()
        self.tail = bytearray()
        self.total = 0
        self.truncated = False

    def add(self, b: bytes) -> None:
        self.total += len(b)
        if len(self.head) < HEAD:
            take = min(HEAD - len(self.head), len(b))
            self.head += b[:take]
            b = b[take:]
        if b:
            self.tail += b
            if len(self.tail) > TAIL:
                del self.tail[: len(self.tail) - TAIL]
                self.truncated = True

    def text(self) -> str:
        if self.total <= MAX_BYTES and not self.truncated:
            return bytes(self.head + self.tail).decode("utf-8", "replace")
        return (
            bytes(self.head).decode("utf-8", "replace")
            + MARK
            + bytes(self.tail).decode("utf-8", "replace")
        )


def prepare(job_root: str | Path, src: str | Path | None = None) -> Path:
    """建 work/<job>/.sbx/<rand>/ 并拷入源树。"""
    rand = "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
    dst = Path(job_root) / ".sbx" / f"{rand}-{uuid.uuid4().hex[:6]}"
    dst.mkdir(parents=True, exist_ok=True)
    if src is not None:
        sp = Path(src)
        if sp.is_dir():
            shutil.copytree(sp, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(sp, dst / sp.name)
    return dst


def run(spec: RunSpec) -> RunResult:
    if not spec.cmd:
        raise SandboxError("cmd 为空")
    cwd = spec.cwd
    if ".sbx" not in Path(cwd).parts:
        raise SandboxError(f"cwd 必须在 work/<job>/.sbx/<rand>/ 下: {cwd}")
    import sys

    if sys.platform == "win32":
        from ._win import run as _run
    else:
        from ._posix import run as _run
    return _run(spec)
