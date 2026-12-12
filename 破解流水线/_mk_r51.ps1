$ErrorActionPreference = 'Continue'
$W = 'D:\bxs495b'
$src = Join-Path $W 'out\r50'
$dst = Join-Path $W 'out\r51'

if (Test-Path $dst) { Remove-Item $dst -Recurse -Force }
Copy-Item $src $dst -Recurse -Force
Write-Output 'copied r50 to r51'

$main = Join-Path $dst 'app\assets\main\index.83574.js'
$new = $main + '.new'

node 'D:\work-jobs\bxs\unpack\fix_bridge.js' $main $new 2>&1 | ForEach-Object { Write-Output "  $_" }

if (Test-Path $new) {
  Move-Item $new $main -Force
  Write-Output ("  r51 main = " + (Get-Item $main).Length + ' B')
} else {
  Write-Output '  FAIL'
}
