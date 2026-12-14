param([int]$Seconds = 90, [string]$Label = 'A', [string]$Out)
# Sampler ringan: CPU total, RAM tersedia, CPU/WS per kelompok proses. Hanya membaca counter.
$cores = [Environment]::ProcessorCount
$groups = @('terminal64', 'Code', 'claude', 'msedge', 'msedgewebview2', 'CSFalconContainer', 'svchost', 'powershell')
function Snap { $h = @{}; foreach ($g in $groups) { $p = Get-Process $g -ErrorAction SilentlyContinue; $h[$g] = @{ t =[double](($p | ForEach-Object { $_.TotalProcessorTime.TotalSeconds } | Measure-Object -Sum).Sum); ws = [double](($p | Measure-Object WorkingSet64 -Sum).Sum); pm = [double](($p | Measure-Object PrivateMemorySize64 -Sum).Sum) } }; $h }
$rows = @()
$s0 = Snap; $t0 = Get-Date
$ctr = Get-Counter -Counter '\Processor(_Total)\% Processor Time', '\Memory\Available MBytes' -SampleInterval 2 -MaxSamples ([int]($Seconds / 2))
foreach ($c in $ctr) { $rows += [pscustomobject]@{ t = $c.Timestamp.ToString('HH:mm:ss'); cpu = [math]::Round($c.CounterSamples[0].CookedValue, 1); availMB = [math]::Round($c.CounterSamples[1].CookedValue, 0) } }
$s1 = Snap; $el = ((Get-Date) - $t0).TotalSeconds
$rows | Export-Csv -NoTypeInformation -Path $Out
$cpu = $rows.cpu | Measure-Object -Average -Minimum -Maximum
$sorted = $rows.cpu | Sort-Object; $p95 = $sorted[[int][math]::Floor(0.95 * ($sorted.Count - 1))]
$av = $rows.availMB | Measure-Object -Average -Minimum
$os = Get-CimInstance Win32_OperatingSystem
"[$Label] durasi {0:N0} s, sampel {1}" -f $el, $rows.Count
"[$Label] CPU total %: rata {0:N1} | min {1:N1} | p95 {2:N1} | maks {3:N1}" -f $cpu.Average, $cpu.Minimum, $p95, $cpu.Maximum
"[$Label] RAM tersedia MB: rata {0:N0} | min {1:N0} | total {2:N0} | commit {3:N0}/{4:N0} MB" -f $av.Average, $av.Minimum, ($os.TotalVisibleMemorySize / 1KB), (($os.TotalVirtualMemorySize - $os.FreeVirtualMemory) / 1KB), ($os.TotalVirtualMemorySize / 1KB)
foreach ($g in $groups) { $d = $s1[$g].t - $s0[$g].t; if ($s1[$g].ws -gt 0) { "[$Label] {0,-18} CPU {1,5:N2}% mesin | WS {2,6:N0} MB | private {3,6:N0} MB" -f $g, (100 * $d / $el / $cores), ($s1[$g].ws / 1MB), ($s1[$g].pm / 1MB) } }
