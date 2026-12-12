$ErrorActionPreference = 'Continue'
$c = 'C:\Users\pony\AppData\Roaming\npm\claude.cmd'
Write-Output "=== exists: $(Test-Path $c)"
if (Test-Path $c) {
  Write-Output '=== --help（前 80 行）'
  & cmd /c "`"$c`" --help 2>&1" | Select-Object -First 80
}
