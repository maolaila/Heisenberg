$ErrorActionPreference = 'Continue'
$W = 'D:\bxs495b'
$tree = $args[0]
$port = [int]$args[1]
$cdp = [int]$args[2]
$tag = $args[3]
$wait = if ($args.Count -ge 5) { $args[4] } else { '150' }

Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3

$env:GL_MODE = 'swiftshader'
Push-Location (Join-Path $W 'tools')
$out = node render3.js $tree $port $cdp $tag $wait 2>&1
Pop-Location

$out | ForEach-Object { Write-Output $_ }

Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
