"""沙箱自检四例 + 截断 + 隔离。缺一不绿，不许进下一步。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from bxs.sandbox import RunSpec, prepare, run

SCRIPTS = Path(__file__).resolve().parent / "scripts"


@pytest.fixture()
def job_root(tmp_path):
    root = tmp_path / "work" / "selftest"
    root.mkdir(parents=True)
    return root


def _run(job_root, name, **kw):
    cwd = prepare(job_root, SCRIPTS / name)
    return run(RunSpec(cmd=(sys.executable, str(cwd / name)), cwd=str(cwd), **kw))


def test_normal_ok(job_root):
    r = _run(job_root, "normal.py", timeout=30)
    assert r.code == "OK", (r.code, r.err[-500:])
    assert r.rc == 0
    assert "hello from sandbox" in r.out
    assert r.out.isprintable() or "\n" in r.out


def test_infinite_loop_timeout(job_root):
    r = _run(job_root, "loop.py", timeout=3, mem_mb=512)
    assert r.code == "S_TIMEOUT", (r.code, r.rc, r.err[-300:])
    assert r.killed is True
    assert 2500 <= r.dur_ms < 20000


def test_memory_eat_oom(job_root):
    r = _run(job_root, "eatmem.py", timeout=60, mem_mb=256)
    assert r.code == "S_OOM", (r.code, r.rc, r.err[-400:])
    assert not r.killed


def test_fork_bomb_killed(job_root):
    r = _run(job_root, "forkbomb.py", timeout=90, nproc=6, mem_mb=512)
    assert r.code == "S_KILLED", (r.code, r.rc, r.err[-400:])
    assert r.limits_soft is False, "job object 未生效，孙进程可逃逸"


def test_truncation(tmp_path):
    root = tmp_path / "work" / "trunc"
    cwd = prepare(root)
    (cwd / "big.py").write_text(
        "import sys\nchunk='x'*1024\n"
        "for i in range(2000):\n    sys.stdout.write(chunk+str(i)+'\\n')\n",
        encoding="utf-8",
    )
    r = run(RunSpec(cmd=(sys.executable, str(cwd / "big.py")), cwd=str(cwd), timeout=60))
    assert r.code == "S_TRUNC", (r.code, r.rc)
    assert r.rc == 0
    assert len(r.out.encode()) <= 1024 * 1024 + 128
    assert "[bx.sandbox: truncated]" in r.out


def test_isolation(job_root):
    from bxs.sandbox import SandboxError

    with pytest.raises(SandboxError):
        run(RunSpec(cmd=(sys.executable, "-c", "pass"), cwd=str(job_root)))
