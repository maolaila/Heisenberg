"""Windows 后端。

关键设计（踩过的坑）：
- 必须用**命名 Job Object**，否则孙进程（孙孙进程）在父进程 assign 之前就逃逸，
  fork 炸弹会把整台机器打死。
- 父进程与 _boot 都尝试 assign：父进程 assign 失败时（子进程已在 job 内），
  _boot 的 assign 成功即够。两端都幂等。
- 触顶判定三路：①创建进程失败 ②退出码 ③job 内进程数达到 ACTIVE_PROCESS_LIMIT。
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import threading
import time
import uuid
from ctypes import wintypes

from . import MARK, OOM_EXIT, RunResult, SandboxError, _Buf

_K32 = ctypes.WinDLL("kernel32", use_last_error=True)
_K32.CreateJobObjectW.restype = wintypes.HANDLE
_K32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
_K32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
_K32.QueryInformationJobObject.argtypes = [
    wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)
]
_K32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
_K32.OpenJobObjectW.restype = wintypes.HANDLE
_K32.OpenJobObjectW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
_K32.CloseHandle.argtypes = [wintypes.HANDLE]
_K32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
_K32.GetCurrentProcess.restype = wintypes.HANDLE


class _IO_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_ulonglong),
        ("WriteOperationCount", ctypes.c_ulonglong),
        ("OtherOperationCount", ctypes.c_ulonglong),
        ("ReadTransferCount", ctypes.c_ulonglong),
        ("WriteTransferCount", ctypes.c_ulonglong),
        ("OtherTransferCount", ctypes.c_ulonglong),
    ]


class _BASIC(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", ctypes.c_uint32),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_uint32),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_uint32),
        ("SchedulingClass", ctypes.c_uint32),
    ]


class _EXT(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BASIC),
        ("IoInfo", _IO_COUNTERS),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class _ACCT(ctypes.Structure):
    _fields_ = [
        ("TotalUserTime", ctypes.c_int64),
        ("TotalKernelTime", ctypes.c_int64),
        ("ThisPeriodTotalUserTime", ctypes.c_int64),
        ("ThisPeriodTotalKernelTime", ctypes.c_int64),
        ("TotalPageFaultCount", ctypes.c_uint32),
        ("TotalProcesses", ctypes.c_uint32),
        ("ActiveProcesses", ctypes.c_uint32),
        ("TotalTerminatedProcesses", ctypes.c_uint32),
    ]


_EXT_INFO = 9
_BASIC_ACCT = 1
_LIMIT_PROCESS_MEMORY = 0x00000100
_LIMIT_ACTIVE_PROCESS = 0x00000008
_LIMIT_JOB_MEMORY = 0x00000200
NO_MEM = 0xC0000017


def _make_job(name: str, mem_mb: int, nproc: int, job_mem_mb: int):
    job = _K32.CreateJobObjectW(None, name)
    if not job:
        raise SandboxError(f"CreateJobObjectW 失败: {ctypes.get_last_error()}")
    ext = _EXT()
    flags = 0
    if mem_mb > 0:
        flags |= _LIMIT_PROCESS_MEMORY
        ext.ProcessMemoryLimit = mem_mb * 1024 * 1024
    if job_mem_mb > 0:
        flags |= _LIMIT_JOB_MEMORY
        ext.JobMemoryLimit = job_mem_mb * 1024 * 1024
    if nproc > 0:
        flags |= _LIMIT_ACTIVE_PROCESS
        ext.BasicLimitInformation.ActiveProcessLimit = nproc
    ext.BasicLimitInformation.LimitFlags = flags
    if not _K32.SetInformationJobObject(job, _EXT_INFO, ctypes.byref(ext), ctypes.sizeof(ext)):
        err = ctypes.get_last_error()
        _K32.CloseHandle(job)
        raise SandboxError(f"SetInformationJobObject 失败: {err}")
    return job


def _active(job) -> tuple[int, int]:
    """返回 (active, total)。total 是累计创建过的进程数，用来判 spawn 触顶。"""
    acct = _ACCT()
    got = wintypes.DWORD(0)
    if not _K32.QueryInformationJobObject(job, _BASIC_ACCT, ctypes.byref(acct), ctypes.sizeof(acct), ctypes.byref(got)):
        return 0, 0
    return int(acct.ActiveProcesses), int(acct.TotalProcesses)


def _kill_tree(pid: int) -> None:
    try:
        import psutil
    except ImportError:
        try:
            os.kill(pid, 9)
        except OSError:
            pass
        return
    try:
        parent = psutil.Process(pid)
        procs = [parent] + parent.children(recursive=True)
    except psutil.NoSuchProcess:
        return
    for p in procs:
        try:
            p.terminate()
        except psutil.Error:
            pass
    _, alive = psutil.wait_procs(procs, timeout=3)
    for p in alive:
        try:
            p.kill()
        except psutil.Error:
            pass
    psutil.wait_procs(alive, timeout=3)


def _wrap(cmd: list[str]) -> list[str]:
    boot = str((__import__("pathlib").Path(__file__).resolve().parent) / "_boot.py")
    if cmd[0].lower().endswith(".py"):
        return [sys.executable, boot, *cmd]
    if len(cmd) > 1 and Path_named_python(cmd[0]) and cmd[1].lower().endswith(".py"):
        return [cmd[0], boot, *cmd[1:]]
    return cmd


def Path_named_python(exe: str) -> bool:
    return "python" in os.path.basename(exe).lower()


def _pump(pipe, buf: _Buf, done: threading.Event) -> None:
    try:
        for chunk in iter(lambda: pipe.read(65536), b""):
            buf.add(chunk)
    except (OSError, ValueError):
        pass
    finally:
        done.set()


def run(spec) -> RunResult:
    cmd = _wrap(list(spec.cmd))
    name = f"bxsbx-{uuid.uuid4().hex}"
    env = {
        "PATH": os.environ.get("PATH", ""),
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
        "HOME": str(spec.cwd),
        "PYTHONHASHSEED": str(spec.seed),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUNBUFFERED": "1",
        "BX_JOB_NAME": name,
        "BX_SEED": str(spec.seed),
    }
    if os.environ.get("LANG"):
        env["LANG"] = os.environ["LANG"]
    if not spec.net:
        env["NO_NET"] = "1"
        env["http_proxy"] = ""
        env["https_proxy"] = ""
    env.update({k: str(v) for k, v in (spec.env or {}).items()})

    job_mem = spec.mem_mb * 3 if spec.nproc and spec.nproc > 8 else spec.mem_mb
    job = _make_job(name, spec.mem_mb, spec.nproc, job_mem)
    t0 = time.monotonic()
    try:
        proc = subprocess.Popen(
            cmd, cwd=str(spec.cwd), env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True,
        )
    except OSError as e:
        _K32.CloseHandle(job)
        raise SandboxError(f"无法起进程: {e}") from e

    assigned = bool(_K32.AssignProcessToJobObject(job, wintypes.HANDLE(int(proc._handle))))

    out_buf, err_buf = _Buf(), _Buf()
    out_done, err_done = threading.Event(), threading.Event()
    threading.Thread(target=_pump, args=(proc.stdout, out_buf, out_done), daemon=True).start()
    threading.Thread(target=_pump, args=(proc.stderr, err_buf, err_done), daemon=True).start()

    timed_out = False
    limit_hit = False
    peak_active = 0
    while proc.poll() is None:
        if time.monotonic() - t0 >= spec.timeout:
            timed_out = True
            break
        if spec.nproc > 0:
            act, total = _active(job)
            peak_active = max(peak_active, act)
            # ACTIVE_PROCESS_LIMIT 是"最多 nproc 个"，达到即视为触顶
            if not limit_hit and (act >= spec.nproc or total >= spec.nproc):
                limit_hit = True
        time.sleep(0.02)

    if timed_out:
        _K32.TerminateJobObject(job, 1)
        _kill_tree(proc.pid)
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            pass
    elif spec.nproc > 0:
        act, total = _active(job)
        peak_active = max(peak_active, act)
        if act >= spec.nproc or total >= spec.nproc:
            limit_hit = True
    rc = proc.returncode if proc.returncode is not None else -1

    # 主进程退出后仍可能有孙进程持有管道；给 3s 自然收尾，再杀树收尾
    for done in (out_done, err_done):
        if not done.wait(2.0):
            _kill_tree(proc.pid)
            _K32.TerminateJobObject(job, 1)
            done.wait(3.0)

    dur_ms = int((time.monotonic() - t0) * 1000)
    out, err = out_buf.text(), err_buf.text()
    err_for_code = err
    if rc == OOM_EXIT or rc == NO_MEM:
        code = "S_OOM"
    elif timed_out:
        code = "S_TIMEOUT"
    elif limit_hit and rc != 0:
        code = "S_KILLED"
    elif out_buf.truncated or err_buf.truncated:
        code = "S_TRUNC"
    else:
        code = "OK"
    soft = (not assigned) or ("__BX_JOB_ASSIGN_FAILED__" in err)
    try:
        proc.stdout.close()
        proc.stderr.close()
    except Exception:
        pass
    _K32.CloseHandle(job)
    return RunResult(
        rc=rc, out=out, err=err, dur_ms=dur_ms,
        killed=timed_out, code=code, net_soft=not spec.net, limits_soft=soft,
    )
