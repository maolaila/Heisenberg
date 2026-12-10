"""bxs 远端调度器 v2：用临时 .ps1 文件，彻底避开引号地狱。

所有执行在 calc；本机只下指令、拉摘要。

用法：
    python remote.py run  <任务名> <命令>      前台跑，写 runs/<name>/run.log
    python remote.py bg   <任务名> <命令>      后台跑，返回 pid
    python remote.py log  <任务名> [行数]
    python remote.py ls
    python remote.py pull <任务名> <远端相对路径> [本地路径]
    python remote.py push <本地文件> <远端路径>

例子：
    python remote.py run crack "cd /d D:\\work-jobs\\bxs\\code\\破解流水线 && python crack2.py ..\\jili采集\\cap100js\\js\\index.2676d.js"
"""
from __future__ import annotations

import base64
import json
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = r"D:\work-jobs\bxs"
RUNS = ROOT + r"\runs"
LOGS = ROOT + r"\logs"
HOST = "calc"
TMPDIR = Path(__file__).resolve().parent / "_tmp_ps"


def ssh_raw(cmd: str, timeout: int = 1800) -> tuple[int, str]:
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", HOST, cmd],
                       capture_output=True, text=True, timeout=timeout,
                       encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def push_text(remote_path: str, text: str) -> None:
    """把文本写到 calc 的指定路径（base64 传输，UTF-8 安全）。"""
    b64 = base64.b64encode(text.encode("utf-8")).decode()
    # 分块避免命令行过长
    n = 4000
    chunks = [b64[i:i + n] for i in range(0, len(b64), n)] or [""]
    remote = remote_path.replace("\\", "/")
    tgt_b64 = base64.b64encode(remote.encode("utf-8")).decode()
    ssh_raw(
        'powershell -NoProfile -NonInteractive -Command '
        f'"$p=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String(\'{tgt_b64}\'));'
        'New-Item -ItemType Directory -Force -Path (Split-Path $p) | Out-Null;'
        'Set-Content -Path $p -Value \'\' -Encoding UTF8"',
        timeout=120)
    for c in chunks:
        ssh_raw(
            'powershell -NoProfile -NonInteractive -Command '
            f'"$p=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String(\'{tgt_b64}\'));'
            f"$s=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{c}'));"
            'Add-Content -Path $p -Value $s -NoNewline -Encoding UTF8"',
            timeout=120)


def run_ps(script: str, timeout: int = 1800) -> tuple[int, str]:
    """在 calc 上跑 PowerShell 脚本（走临时文件 + -File，引号最安全）。"""
    remote = ROOT + r"\cmd\_run.ps1"
    push_text(remote, script)
    return ssh_raw(
        f'powershell -NoProfile -ExecutionPolicy Bypass -File "{remote}"',
        timeout=timeout)


def cmd_run(name: str, command: str) -> int:
    # command 里的 " 换成 \" 交给 cmd /c，避免 PS 解析
    d = f"{RUNS}\\{name}"
    script = f'''$ErrorActionPreference = "Continue"
$ProgressPreference = "SilentlyContinue"
New-Item -ItemType Directory -Force -Path "{d}" | Out-Null
$log = "{d}\\run.log"
$ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
Set-Content -Path $log -Value "[$ts] START {name}" -Encoding UTF8
Add-Content -Path $log -Value "CMD: {command}" -Encoding UTF8
$env:PYTHONIOENCODING = "utf-8"
Set-Location "{ROOT}"
$sw = [Diagnostics.Stopwatch]::StartNew()
cmd /c "{command}" 2>&1 | Tee-Object -FilePath $log -Append
$rc = $LASTEXITCODE
$sw.Stop()
$ts2 = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
"[$ts2] END rc=$rc elapsed=$([math]::Round($sw.Elapsed.TotalSeconds,1))s" | Tee-Object -FilePath $log -Append
"RC=$rc ELAPSED=$([math]::Round($sw.Elapsed.TotalSeconds,1))"
'''
    rc, out = run_ps(script, timeout=2400)
    print(out.rstrip())
    return rc


def cmd_bg(name: str, command: str) -> int:
    d = f"{RUNS}\\{name}"
    log = f"{d}\\run.log"
    script = f'''$ErrorActionPreference = "Continue"
New-Item -ItemType Directory -Force -Path "{d}" | Out-Null
$ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
Set-Content -Path "{log}" -Value "[$ts] START {name}" -Encoding UTF8
Add-Content -Path "{log}" -Value "CMD: {command}" -Encoding UTF8
$inner = 'cmd.exe /d /c "cd /d {ROOT} && {command} >> "{log}" 2>&1"'
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{{
  CommandLine = $inner
  CurrentDirectory = '{ROOT}'
}}
if ($r.ReturnValue -ne 0) {{ throw "start failed: $($r.ReturnValue)" }}
"PID=$($r.ProcessId)"
'''
    rc, out = run_ps(script, timeout=300)
    print(out.strip())
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("PID="):
            meta = Path(__file__).resolve().parent / "_remote_pids.json"
            data = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else {}
            data[name] = {"pid": line[4:], "command": command,
                          "ts": time.strftime("%Y-%m-%d %H:%M:%S")}
            meta.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                            encoding="utf-8")
    return rc


def cmd_log(name: str, lines: int = 40) -> int:
    rc, out = run_ps(f'Get-Content "{RUNS}\\{name}\\run.log" -Tail {lines} '
                     '-ErrorAction SilentlyContinue', timeout=300)
    print(out.rstrip())
    return rc


def cmd_ls() -> int:
    script = f'''Get-ChildItem "{RUNS}" -Directory -ErrorAction SilentlyContinue |
  Sort-Object LastWriteTime -Descending | ForEach-Object {{
    $log = Join-Path $_.FullName "run.log"
    $last = "(no log)"
    if (Test-Path $log) {{
      $c = Get-Content $log -Tail 1 -ErrorAction SilentlyContinue
      if ($c) {{ $last = $c }}
    }}
    "{{0,-26}} {{1,-19}} {{2}}" -f $_.Name, $_.LastWriteTime.ToString("MM-dd HH:mm"), $last
  }}'''
    rc, out = run_ps(script, timeout=300)
    print(out.rstrip())
    return rc


def cmd_pull(name: str, remote_file: str, local: str | None = None) -> int:
    src = f"calc:{RUNS}\\{name}\\{remote_file}".replace("\\", "/")
    dst = local or str(Path(__file__).resolve().parent /
                       f"pull_{name}_{Path(remote_file).name}")
    r = subprocess.run(["scp", src, dst], capture_output=True, text=True)
    print("rc =", r.returncode, (r.stderr or "")[:200], "->", dst)
    return r.returncode


def cmd_push(local: str, remote: str) -> int:
    r = subprocess.run(["scp", str(Path(local).resolve()),
                        f"calc:{remote}".replace("\\", "/")],
                       capture_output=True, text=True)
    print("rc =", r.returncode, (r.stderr or "")[:200])
    return r.returncode


def main() -> int:
    TMPDIR.mkdir(exist_ok=True)
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    op = sys.argv[1]
    if op == "run" and len(sys.argv) >= 4:
        return cmd_run(sys.argv[2], sys.argv[3])
    if op == "bg" and len(sys.argv) >= 4:
        return cmd_bg(sys.argv[2], sys.argv[3])
    if op == "log" and len(sys.argv) >= 3:
        return cmd_log(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 40)
    if op == "ls":
        return cmd_ls()
    if op == "pull" and len(sys.argv) >= 4:
        return cmd_pull(sys.argv[2], sys.argv[3],
                        sys.argv[4] if len(sys.argv) > 4 else None)
    if op == "push" and len(sys.argv) >= 4:
        return cmd_push(sys.argv[2], sys.argv[3])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
