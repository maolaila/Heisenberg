$ErrorActionPreference = 'Continue'
$dst = 'D:\gh-deliver\bis_E_noop'

Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3

$env:GL_MODE = 'swiftshader'
Write-Output '########## E 长跑 240s'
node D:\work-jobs\bxs\unpack\render3.js $dst 19290 19790 E_LONG 240 2>&1 | ForEach-Object { Write-Output $_ }

Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Write-Output 'ALLDONE'
