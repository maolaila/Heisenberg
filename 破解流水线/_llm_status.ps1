$ErrorActionPreference = 'Continue'
Write-Output '=== llama-server 进程与端口'
Get-CimInstance Win32_Process -Filter "name='llama-server.exe'" |
  ForEach-Object {
    "  PID=$($_.ProcessId)"
    "  CMD=$($_.CommandLine)"
  }

Write-Output ''
Write-Output '=== 监听端口（8080 / 8081 / 11434）'
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
  Where-Object { $_.LocalPort -in @(8080,8081,11434) } |
  ForEach-Object { "  $($_.LocalAddress):$($_.LocalPort)  PID=$($_.OwningProcess)" }

Write-Output ''
Write-Output '=== 模型目录'
Get-ChildItem 'D:\models\llm' -Directory -ErrorAction SilentlyContinue |
  ForEach-Object {
    $sz = (Get-ChildItem $_.FullName -File -Recurse -ErrorAction SilentlyContinue |
           Measure-Object Length -Sum).Sum
    "  {0,-32} {1,7:N1} GB" -f $_.Name, ($sz/1GB)
  }
