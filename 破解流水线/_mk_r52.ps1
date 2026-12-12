$ErrorActionPreference = 'Continue'
$W = 'D:\bxs495b'

# r52 从 r37 复制整树（保证其它文件一致），只换主文件
$src = Join-Path $W 'out\r37'
$dst = Join-Path $W 'out\r52'
if (Test-Path $dst) { Remove-Item $dst -Recurse -Force }
Copy-Item $src $dst -Recurse -Force
Write-Output 'copied r37 to r52'

node 'D:\work-jobs\bxs\unpack\mk_r52.js' 2>&1 | ForEach-Object { Write-Output "  $_" }

$main = Join-Path $dst 'app\assets\main\index.83574.js'
if (Test-Path $main) { Write-Output ("  r52 main = " + (Get-Item $main).Length + ' B') }
