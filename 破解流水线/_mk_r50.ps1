$ErrorActionPreference = 'Continue'
$W = 'D:\bxs495b'
$src = "$W\out\r37"
$dst = "$W\out\r50"

# 复制 r37 整棵树
if (Test-Path $dst) { Remove-Item $dst -Recurse -Force }
Copy-Item $src $dst -Recurse -Force
Write-Output "copied r37 -> r50"

# 应用 d9g 修复
$main = "$dst\app\assets\main\index.83574.js"
node D:\work-jobs\bxs\unpack\fix_d9g.js $main "$main.new" 2>&1 | ForEach-Object { Write-Output "  $_" }
if (Test-Path "$main.new") {
  Move-Item "$main.new" $main -Force
  Write-Output ("  r50 main = " + (Get-Item $main).Length + " B")
} else {
  Write-Output "  !! fix 没产出"
}
