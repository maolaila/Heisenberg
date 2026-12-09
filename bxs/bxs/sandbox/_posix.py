"""POSIX 后端：setsid（仅此处一次）+ rlimit + killpg 整组。"""

from __future__ import annotations

import os
import resource
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import OOM_EXIT, RunResult, SandboxError, _Buf


def _preexec(spec):
    def _set():
        resource.setrlimit(resource.RLIMIT_CPU, (spec.cpu, spec.cpu + 1))
        if spec.mem_mb > 0:
            lim = spec.mem_mb << 20
            resource.setrlimit(resource.RLIMIT_AS, (lim, lim))
        if spec.nofile > 0:
            resource.setrlimit(resource.RLIMIT_NOFILE, (spec.nofile, spec.nofile))
        if spec.nproc > 0:
            try:
                resource.setrlimit(resource.RLIMIT_NPROC, (spec.nproc, spec.nproc))
            except (ValueError, OSError):
                pass
        os.environ["BX_SEED"] = str(spec.seed)

    return _set


def _pump(pipe, buf: _Buf, done: threading.Event) -> None:
    try:
        for chunk in iter(lambda: pipe.read(65536), b""):
            buf.add(chunk)
    except (OSError, ValueError):
        pass
    finally:
        done.set()


def _wrap(cmd: list[str]) -> list[str]:
    boot = str(Path(__file__).resolve().parent / "_boot.py")
    if cmd[0].lower().endswith(".py"):
        return [sys.executable, boot, *cmd]
    if len(cmd) > 1 and "python" in os.path.basename(cmd[0]).lower() and cmd[1].lower().endswith(".py"):
        return [cmd[0], boot, *cmd[1:]]
    return cmd


def run(spec) -> RunResult:
    cmd = _wrap(list(spec.cmd))
    env = {
        "PATH": os.environ.get("PATH", ""),
        "LANG": os.environ.get("LANG", "C.UTF-8"),
        "HOME": str(spec.cwd),
        "PYTHONHASHSEED": str(spec.seed),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUNBUFFERED": "1",
    }
    if not spec.net:
        env["NO_NET"] = "1"
        env["http_proxy"] = ""
        env["https_proxy"] = ""
    env.update({k: str(v) for k, v in (spec.env or {}).items()})

    t0 = time.monotonic()
    try:
        proc = subprocess.Popen(
            cmd, cwd=str(spec.cwd), env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True, preexec_fn=_preexec(spec),
        )
    except OSError as e:
        raise SandboxError(f"无法起进程: {e}") from e

    out_buf, err_buf = _Buf(), _Buf()
    out_done, err_done = threading.Event(), threading.Event()
    threading.Thread(target=_pump, args=(proc.stdout, out_buf, out_done), daemon=True).start()
    threading.Thread(target=_pump, args=(proc.stderr, err_buf, err_done), daemon=True).start()

    timed_out = False
    while proc.poll() is None:
        if time.monotonic() - t0 >= spec.timeout:
            timed_out = True
            break
        time.sleep(0.02)

    if timed_out:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except OSError:
            pass
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and proc.poll() is None:
            time.sleep(0.05)
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                pass
    for done in (out_done, err_done):
        if not done.wait(2.0):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                pass
            done.wait(3.0)

    rc = proc.returncode if proc.returncode is not None else -1
    dur_ms = int((time.monotonic() - t0) * 1000)
    out, err = out_buf.text(), err_buf.text()
    sig = -rc if rc < 0 else 0
    if timed_out:
        code = "S_TIMEOUT"
    elif rc in (OOM_EXIT, 134
                ) or sig == signal.SIGXCPU:
        code = "S_OOM"
    elif sig == signal.SIGKILL or "Errno 11" in err or "Errno 12" in err:
        code = "S_KILLED"
    elif out_buf.truncated or err_buf.truncated:
        code = "S_TRUNC"
    else:
        code = "OK"
    return RunResult(rc=rc, out=out, err=err, dur_ms=dur_ms,
                     killed=timed_out, code=code, net_soft=not spec.net)
