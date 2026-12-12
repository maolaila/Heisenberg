$ErrorActionPreference = 'Continue'

Write-Output '=== 凭据文件'
foreach ($f in @(
  'C:\Users\pony\.claude\.credentials.json',
  'C:\Users\pony\.claude.json'
)) {
  if (Test-Path $f) {
    $i = Get-Item $f
    Write-Output ("  {0}  {1:N0} B  最后写入 {2}" -f (Split-Path $f -Leaf), $i.Length, $i.LastWriteTime)
  } else {
    Write-Output "  缺: $f"
  }
}

Write-Output ''
Write-Output '=== 凭据里是哪种登录方式（不打印敏感值）'
$c = Get-Content 'C:\Users\pony\.claude\.credentials.json' -Raw -ErrorAction SilentlyContinue
if ($c) {
  $o = $c | ConvertFrom-Json
  $keys = $o.PSObject.Properties.Name
  Write-Output ("  顶层字段: " + ($keys -join ', '))
  if ($o.claudeAiOauth) {
    $ok = $o.claudeAiOauth.PSObject.Properties.Name
    Write-Output ("  claudeAiOauth 字段: " + ($ok -join ', '))
    if ($o.claudeAiOauth.subscriptionType) {
      Write-Output ("  subscriptionType: " + $o.claudeAiOauth.subscriptionType)
    }
    if ($o.claudeAiOauth.expiresAt) {
      $exp = [DateTimeOffset]::FromUnixTimeMilliseconds([int64]$o.claudeAiOauth.expiresAt).LocalDateTime
      Write-Output ("  token 过期: " + $exp)
    }
  }
}

Write-Output ''
Write-Output '=== 环境变量里有没有 API key（不打印值）'
foreach ($n in @('ANTHROPIC_API_KEY','ANTHROPIC_AUTH_TOKEN','CLAUDE_CODE_OAUTH_TOKEN')) {
  $v = [Environment]::GetEnvironmentVariable($n, 'User')
  $m = [Environment]::GetEnvironmentVariable($n, 'Machine')
  if ($v) { Write-Output "  [User]    $n  长度=$($v.Length)" }
  if ($m) { Write-Output "  [Machine] $n  长度=$($m.Length)" }
}

Write-Output ''
Write-Output '=== 当前 claude 进程'
Get-Process claude -ErrorAction SilentlyContinue | ForEach-Object {
  Write-Output ("  PID=$($_.Id) 启动=$($_.StartTime) 内存={0:N0}MB" -f ($_.WorkingSet64/1MB))
}
