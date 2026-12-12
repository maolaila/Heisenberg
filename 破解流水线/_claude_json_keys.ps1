$ErrorActionPreference = 'Continue'
$p = 'C:\Users\pony\.claude.json'
$o = Get-Content $p -Raw | ConvertFrom-Json
Write-Output '=== .claude.json 顶层字段'
$o.PSObject.Properties | ForEach-Object {
  $n = $_.Name
  $v = $_.Value
  $t = if ($null -eq $v) { 'null' } elseif ($v -is [string]) { "str($($v.Length))" }
       elseif ($v -is [array]) { "arr($($v.Count))" }
       elseif ($v -is [PSCustomObject]) { "obj($($v.PSObject.Properties.Name.Count))" }
       else { $v.GetType().Name }
  Write-Output ("  {0,-28} {1}" -f $n, $t)
}

Write-Output ''
Write-Output '=== projects 下的 key（会话历史目录）'
if ($o.projects) {
  $o.projects.PSObject.Properties.Name | ForEach-Object { Write-Output "  $_" }
}

Write-Output ''
Write-Output '=== 这里有没有敏感的历史条目（数量）'
if ($o.projects) {
  foreach ($k in $o.projects.PSObject.Properties.Name) {
    $v = $o.projects.$k
    $h = if ($v.history) { $v.history.Count } else { 0 }
    Write-Output ("  {0,-40} history={1}" -f $k, $h)
  }
}
