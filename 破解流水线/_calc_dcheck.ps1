$ErrorActionPreference = 'Continue'
$d = 'D:\work-jobs\bxs\deliver'

Write-Output '=== 交付包结构（顶层）'
Get-ChildItem $d | ForEach-Object { "  {0}  {1}" -f $(if($_.PSIsContainer){"[DIR] "}else{"[FILE]"}), $_.Name }

Write-Output ''
Write-Output '=== 抽查 1 个游戏的完整内容'
$g = Get-ChildItem $d -Directory | Where-Object { $_.Name -notmatch '^_' } | Select-Object -First 1
"  dir: $($g.Name)"
Get-ChildItem $g.FullName | ForEach-Object { "    {0,-22} {1,10:N0}B" -f $_.Name, $_.Length }

Write-Output ''
Write-Output '=== 该游戏的 README.md'
Get-Content "$($g.FullName)\README.md" -Encoding UTF8 | Select-Object -First 40

Write-Output ''
Write-Output '=== 语法校验抽查（前 3 个 cracked.js）'
$i = 0
foreach($gd in (Get-ChildItem $d -Directory | Where-Object { $_.Name -notmatch '^_' } | Select-Object -First 3)){
  $f = Join-Path $gd.FullName 'cracked.js'
  $r = node --check $f 2>&1
  $ok = $LASTEXITCODE -eq 0
  "  {0,-34} {1}" -f $gd.Name, $(if($ok){"PASS"}else{"FAIL: $r"})
  $i++
}
