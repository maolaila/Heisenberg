$ErrorActionPreference = 'Continue'
$exe = 'C:\Users\pony\AppData\Roaming\npm\claude.cmd'

Write-Output '=== 用新凭据做一次最小调用'
$out = & cmd.exe /c "echo hi | `"$exe`" -p --model claude-opus-5-5 --allowedTools Read 2>&1" 2>&1
$out | Select-Object -First 12 | ForEach-Object { Write-Output "  $_" }

Write-Output ''
Write-Output '=== 是否有认证错误'
$joined = ($out -join ' ').ToLower()
$errs = @('invalid api key','authentication','unauthorized','401','expired','please log in','not logged in')
$hit = $errs | Where-Object { $joined -match [regex]::Escape($_) }
if ($hit) { Write-Output ("  !! 发现: " + ($hit -join ', ')) } else { Write-Output '  无认证错误迹象' }
