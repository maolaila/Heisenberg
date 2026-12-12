$ErrorActionPreference = 'Continue'

$dir  = $args[0]
$port = [int]$args[1]
$cdp  = [int]$args[2]
$wait = if ($args.Count -ge 4) { $args[3] } else { '90' }
$tag  = if ($args.Count -ge 5) { $args[4] } else { 'RUN' }

Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3

$env:GL_MODE = 'swiftshader'
$env:PYTHONIOENCODING = 'utf-8'

$out = "D:\work-jobs\bxs\logs\run_$tag.log"
if (-not (Test-Path 'D:\work-jobs\bxs\logs')) { New-Item -ItemType Directory -Force -Path 'D:\work-jobs\bxs\logs' | Out-Null }

node D:\work-jobs\bxs\unpack\render3.js $dir $port $cdp $tag $wait *>&1 | Tee-Object -FilePath $out

Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Write-Output "LOG=$out"
