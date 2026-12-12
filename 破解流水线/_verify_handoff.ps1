$ErrorActionPreference = 'Continue'
$h = 'D:\work-jobs\bxs\handoff'

Write-Output '=== 交接包清单'
Get-ChildItem $h -Recurse -File | ForEach-Object {
  $rel = $_.FullName.Replace("$h\", '')
  Write-Output ("  {0,-40} {1,8:N0} B" -f $rel, $_.Length)
}

Write-Output ''
Write-Output '=== 版本清单（前 12 条）'
node -e "const d=require(D:/work-jobs/bxs/handoff/versions/inventory.json);d.slice(0,12).forEach(v=>console.log('  '+v.name.padEnd(22)+' flag0='+v.flagZeroLeft+' u3empty='+v.u3Empty+' trap='+(v.trapCacheFixed||0)+' l6='+v.l6CallSites));"

Write-Output ''
Write-Output '=== 去味复检（交接包全文）'
$banned = @('obfusc','jscrambler','deobf','crack','anti-debug','minify','mangle','bypass','poison','flatten')
$hits = @()
Get-ChildItem $h -Recurse -Include *.md,*.json | ForEach-Object {
  $t = (Get-Content $_.FullName -Raw -Encoding utf8).ToLower()
  foreach ($b in $banned) { if ($t -match [regex]::Escape($b)) { $hits += "$($_.Name):$b" } }
}
if ($hits.Count) { Write-Output ('  FAIL: ' + ($hits -join ', ')) } else { Write-Output '  PASS' }
