$ErrorActionPreference = 'Continue'
$src = 'D:\gh-deliver\bis_A_unflag_only'
$dst = 'D:\gh-deliver\bis_E_noop'
$rel = 'bkex\assets\main\index.83574.js'

New-Item -ItemType Directory -Force -Path "$dst\files\bkex\assets\main" | Out-Null
Copy-Item "$src\manifest.json" "$dst\manifest.json" -Force

Write-Output '########## 重建 E'
node D:\work-jobs\bxs\unpack\fix_u3e.js "$src\files\$rel" "$dst\files\$rel" 2>&1 | ForEach-Object { Write-Output ('  ' + $_) }

Write-Output ''
Write-Output ('  manifest: ' + (Test-Path "$dst\manifest.json"))
Write-Output ('  file    : ' + (Test-Path "$dst\files\$rel"))
if (Test-Path "$dst\files\$rel") { Write-Output ('  size    : ' + (Get-Item "$dst\files\$rel").Length) }
