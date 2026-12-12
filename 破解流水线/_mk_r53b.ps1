$ErrorActionPreference = 'Continue'
$W = 'D:\bxs495b'
$src = Join-Path $W 'out\r50'
$dst = Join-Path $W 'out\r53'

if (Test-Path $dst) { Remove-Item $dst -Recurse -Force }
New-Item -ItemType Directory -Force -Path $dst | Out-Null

# 只复制主文件（其它文件 r53 用不到，验证时走 capture 镜像）
$relMain = 'app\assets\main\index.83574.js'
$srcMain = Join-Path $src $relMain
$dstMain = Join-Path $dst $relMain

New-Item -ItemType Directory -Force -Path (Split-Path $dstMain) | Out-Null
Write-Output 'copy main only'
Copy-Item $srcMain $dstMain -Force

$new = $dstMain + '.new'
node 'D:\work-jobs\bxs\unpack\fix_bridge2.js' $dstMain $new 2>&1 | ForEach-Object { Write-Output "  $_" }

if (Test-Path $new) {
  Move-Item $new $dstMain -Force
  Write-Output ('  r53 main = ' + (Get-Item $dstMain).Length + ' B')
} else {
  Write-Output '  FAIL'
}
