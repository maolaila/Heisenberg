$ErrorActionPreference = 'Continue'
$exe = 'C:\Users\pony\AppData\Roaming\npm\claude.cmd'

Write-Output '=== minimal call with new credential'
$out = & cmd.exe /c "echo hi | `"$exe`" -p --model claude-opus-5-5 --allowedTools Read 2>&1" 2>&1
$out | Select-Object -First 10 | ForEach-Object { Write-Output "  $_" }

Write-Output ''
Write-Output '=== auth error check'
$joined = ($out -join ' ').ToLower()
$errs = @('invalid api key','authentication','unauthorized','401','expired','please log in','not logged in','rate limit')
$hit = @()
foreach ($e in $errs) { if ($joined.Contains($e)) { $hit += $e } }
if ($hit.Count -gt 0) {
  Write-Output ("  !! FOUND: " + ($hit -join ', '))
} else {
  Write-Output '  no auth error detected'
}
