# Which programs are using the graphics chip right now
$c = (Get-Counter '\GPU Engine(*engtype_3D)\Utilization Percentage' -SampleInterval 2 -MaxSamples 1).CounterSamples
$c | Where-Object { $_.CookedValue -gt 0.5 } | ForEach-Object {
  $id = [int]([regex]::Match($_.InstanceName, 'pid_(\d+)').Groups[1].Value)
  $p = Get-CimInstance Win32_Process -Filter "ProcessId=$id"
  [pscustomobject]@{ Percent = [math]::Round($_.CookedValue, 1); Id = $id; Name = $p.Name; Started = $p.CreationDate; Headless = ($p.CommandLine -match 'headless') }
} | Sort-Object Percent -Descending | Format-Table -AutoSize
Get-Process blender, chrome -ErrorAction SilentlyContinue | Where-Object MainWindowTitle | Select-Object Id, Name, MainWindowTitle | Format-Table -AutoSize
