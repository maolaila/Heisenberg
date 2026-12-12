$ErrorActionPreference = 'Continue'
$W = 'D:\bxs495b'
$src = Join-Path $W 'out\r37'
$dst = Join-Path $W 'out\r50'

if (Test-Path $dst) { Remove-Item $dst -Recurse -Force }
Copy-Item $src $dst -Recurse -Force
Write-Output "copied r37 to r50"

$main = Join-Path $dst 'app\assets\main\index.83574.js'
$new = $main + '.new'

node 'D:\work-jobs\bxs\unpack\fix_d9g.js' $main $new 2>&1 | ForEach-Object { Write-Output "  $_" }

if (Test-Path $new) {
  Move-Item $new $main -Force
  $len = (Get-Item $main).Length
  Write-Output "  r50 main = $len B"
} else {
  Write-Output '  FAIL: fix produced nothing'
}
