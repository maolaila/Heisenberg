$ErrorActionPreference = 'Continue'
$d = 'D:\work-jobs\bxs\runs\ob3'
$log = "$d\run.log"
New-Item -ItemType Directory -Force -Path $d | Out-Null
$ts = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
Set-Content -Path $log -Value "[$ts] START ob3" -Encoding UTF8
$cmd = 'cmd.exe /d /c "cd /d D:\work-jobs\bxs\code\破解流水线 && python -u observe_task.py >> "' + $log + '" 2>&1"'
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
  CommandLine = $cmd
  CurrentDirectory = 'D:\work-jobs\bxs'
}
"PID=$($r.ProcessId) rc=$($r.ReturnValue)"
"LOG=$log"
