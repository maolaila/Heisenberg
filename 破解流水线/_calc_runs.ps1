$ErrorActionPreference = 'Continue'
Write-Output '=== runs 下所有 autocrack 产物'
$dirs = Get-ChildItem 'D:\work-jobs\bxs\runs' -Directory -Filter 'autocrack-*' -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending
"  共 $($dirs.Count) 次运行"
Write-Output ''
Write-Output '=== 按 hash 归类（只列有 named.js 的）'
$out = @()
foreach($d in $dirs){
  $named = Get-ChildItem $d.FullName -Filter '*.named.js' -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($named) {
    $hash = ($named.BaseName -replace '\.named$','')
    $rep = Join-Path $d.FullName 'report.json'
    $ok = $false
    if (Test-Path $rep) {
      try { $j = Get-Content $rep -Raw | ConvertFrom-Json; $ok = $j.selfcheck.pass } catch {}
    }
    $out += [pscustomobject]@{
      hash = $hash; size = $named.Length; pass = $ok
      run = $d.Name; file = $named.FullName
    }
  }
}
# 同 hash 只保留最新一次
$uniq = $out | Group-Object hash | ForEach-Object { $_.Group | Sort-Object { $_.run } -Descending | Select-Object -First 1 }
"  去重后 $($uniq.Count) 个产物"
Write-Output ''
$uniq | Sort-Object hash | ForEach-Object {
  "  {0,-12} {1,10:N0}B  pass={2,-5} {3}" -f $_.hash.Substring(0,12), $_.size, $_.pass, $_.run
}
