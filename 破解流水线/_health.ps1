$ErrorActionPreference = 'Continue'
$os = Get-CimInstance Win32_OperatingSystem
$cpu = (Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average
Write-Output ("mem_free_gb=" + [math]::Round($os.FreePhysicalMemory/1MB, 1))
Write-Output ("mem_total_gb=" + [math]::Round($os.TotalVisibleMemorySize/1MB, 1))
Write-Output ("cpu_load=" + $cpu)
Write-Output ("procs=" + (Get-Process).Count)
Write-Output '--- top 5 by memory'
Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 5 |
  ForEach-Object { "  {0,-22} {1,8:N0} MB  pid={2}" -f $_.ProcessName, ($_.WorkingSet64/1MB), $_.Id }
Write-Output '--- disk'
Get-PSDrive D | ForEach-Object { "  D free_gb=" + [math]::Round($_.Free/1GB,1) }
