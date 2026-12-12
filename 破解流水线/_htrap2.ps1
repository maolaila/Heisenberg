$ErrorActionPreference = 'Continue'
$src = 'D:\gh-deliver\bis_E_noop'
$dst = 'D:\gh-deliver\bis_H_trap2'
$rel = 'bkex\assets\main\index.83574.js'

New-Item -ItemType Directory -Force -Path "$dst\files\bkex\assets\main" | Out-Null
Copy-Item "$src\manifest.json" "$dst\manifest.json" -Force

Write-Output '########## E + trap 缓存修正'
node D:\work-jobs\bxs\unpack\fix_trap2.js "$src\files\$rel" "$dst\files\$rel" 2>&1 | ForEach-Object { Write-Output ('  ' + $_) }

Write-Output ''
Write-Output ('  file: ' + (Test-Path "$dst\files\$rel"))
if (Test-Path "$dst\files\$rel") { Write-Output ('  size: ' + (Get-Item "$dst\files\$rel").Length) }

Write-Output ''
Write-Output '########## 验证（120s）'
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3
$env:GL_MODE = 'swiftshader'
node D:\work-jobs\bxs\unpack\render3.js $dst 19340 19840 H_TRAP2 120 2>&1 | ForEach-Object { Write-Output $_ }
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Write-Output 'ALLDONE'
