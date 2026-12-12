$ErrorActionPreference = 'Continue'
$exe = 'C:\Users\pony\AppData\Roaming\npm\claude.cmd'

Write-Output '=== ask claude which account it is'
$q = 'What email address is this Claude account logged in as? Reply with only the email address, nothing else.'
$out = & cmd.exe /c "echo $q | `"$exe`" -p --model claude-opus-5-5 --allowedTools Read 2>&1" 2>&1
$out | ForEach-Object { Write-Output "  $_" }
