"""沙箱引导：包装 .py 子命令。

- 把自己挂进命名 Job Object（BX_JOB_NAME），孙进程因此继承资源上限。
- MemoryError → exit 137（沙箱映射 S_OOM）。
- 一切正常 → 脚本自身退出码透传。
"""

from __future__ import annotations

import os
import runpy
import sys

ASSIGN_MARK = "__BX_JOB_ASSIGNED__"
ASSIGN_FAIL = "__BX_JOB_ASSIGN_FAILED__"


def _join_job() -> None:
    name = os.environ.get("BX_JOB_NAME")
    if not name or sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenJobObjectW.restype = wintypes.HANDLE
    k32.OpenJobObjectW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    k32.GetCurrentProcess.restype = wintypes.HANDLE

    JOB_OBJECT_ASSIGN_PROCESS = 0x0001
    h = k32.OpenJobObjectW(JOB_OBJECT_ASSIGN_PROCESS, False, name)
    if not h:
        sys.stderr.write(ASSIGN_FAIL + "\n")
        return
    ok = k32.AssignProcessToJobObject(h, k32.GetCurrentProcess())
    # 已在同一 job 内时 Assign 失败（ERROR_ACCESS_DENIED=5），属正常
    if ok or ctypes.get_last_error() == 5:
        sys.stderr.write(ASSIGN_MARK + "\n")
    else:
        sys.stderr.write(ASSIGN_FAIL + "\n")


def main() -> None:
    _join_job()
    if not sys.argv[1:]:
        sys.stderr.write("bx.sandbox._boot: 缺少脚本参数\n")
        os._exit(64)
    script = sys.argv[1]
    sys.argv = sys.argv[1:]
    sys.path.insert(0, os.path.dirname(os.path.abspath(script)))
    try:
        runpy.run_path(script, run_name="__main__")
    except MemoryError:
        sys.stderr.write("MemoryError\n")
        sys.stderr.flush()
        os._exit(137)
    except SystemExit:
        raise
    except BaseException:
        import traceback

        traceback.print_exc()
        sys.stderr.flush()
        sys.stdout.flush()
        os._exit(1)


if __name__ == "__main__":
    main()
