$ErrorActionPreference = 'Continue'
$c = 'C:\Users\pony\AppData\Roaming\npm\claude.cmd'

Write-Output "=== exists: $(Test-Path $c)"
if (-not (Test-Path $c)) { exit 0 }

Write-Output '=== --help'
$out = & cmd.exe /c "$c --help" 2>&1
$out | Select-Object -First 90 | ForEach-Object { Write-Output $_ }
