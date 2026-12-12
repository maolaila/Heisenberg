$ErrorActionPreference = 'Continue'
$src = 'D:\gh-deliver\bis_E_noop'
$dst = 'D:\gh-deliver\bis_F_opt'
$rel = 'bkex\assets\main\index.83574.js'

New-Item -ItemType Directory -Force -Path "$dst\files\bkex\assets\main" | Out-Null
Copy-Item "$src\manifest.json" "$dst\manifest.json" -Force

Write-Output '########## E + 可选调用'
node D:\work-jobs\bxs\unpack\optcall.js "$src\files\$rel" "$dst\files\$rel" 2>&1 | ForEach-Object { Write-Output ('  ' + $_) }

Write-Output ''
Write-Output '########## 验证（90s）'
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3
$env:GL_MODE = 'swiftshader'
node D:\work-jobs\bxs\unpack\render3.js $dst 19310 19810 F_OPT 90 2>&1 | ForEach-Object { Write-Output $_ }
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Write-Output 'ALLDONE'
