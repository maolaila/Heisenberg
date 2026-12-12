$ErrorActionPreference = 'Continue'
$src = 'D:\gh-deliver\bis_A_unflag_only'
$dst = 'D:\gh-deliver\bis_E_noop'
$rel = 'bkex\assets\main\index.83574.js'

New-Item -ItemType Directory -Force -Path "$dst\files\bkex\assets\main" | Out-Null
Copy-Item "$src\manifest.json" "$dst\manifest.json" -Force

Write-Output '########## 选项 E: U3 -> 空函数'
node D:\work-jobs\bxs\unpack\fix_u3e.js "$src\files\$rel" "$dst\files\$rel" 2>&1 | ForEach-Object { Write-Output ('  ' + $_) }

Write-Output ''
Write-Output '########## 3 分钟内验证（按 claude 的方法）'
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3
$env:GL_MODE = 'swiftshader'
node D:\work-jobs\bxs\unpack\render3.js $dst 19260 19760 E_NOOP 150 2>&1 | ForEach-Object { Write-Output $_ }
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Write-Output 'ALLDONE'
