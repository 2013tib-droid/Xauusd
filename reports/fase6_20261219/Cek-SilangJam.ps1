# Cek silang offset jam ke server NTP independen (bukan sumber sinkron Tencent). Read-only, append CSV.
# Pelengkap Measure-QuantLabClock.ps1 (yang mengukur terhadap time1.tencentyun.com = sumber sinkron).
param([double]$Hours = 30, [int]$IntervalSeconds = 300,
      [string]$Csv = 'C:\QuantLab\evidence\b22-20261219\clock-crosscheck.csv',
      [string[]]$Servers = @('time.windows.com', 'pool.ntp.org'))
$ErrorActionPreference = 'Continue'
if ($IntervalSeconds -lt 60) { throw 'INTERVAL_TOO_SHORT' }
if (-not (Test-Path -LiteralPath $Csv)) { [IO.File]::WriteAllText($Csv, "utc,boot_utc,server,offset_s,raw`n", [Text.UTF8Encoding]::new($false)) }
$sw = [Diagnostics.Stopwatch]::StartNew()
do {
    $boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o')
    foreach ($s in $Servers) {
        $raw = (w32tm /stripchart "/computer:$s" /dataonly /samples:1 2>&1) -join ' '
        $off = ''
        if ($raw -match ',\s*([+-]\d+\.\d+)s') { $off = $Matches[1] }
        $r = ($raw -replace '"', "'" -replace '\s+', ' ').Trim()
        if ($r.Length -gt 200) { $r = $r.Substring(0, 200) }
        [IO.File]::AppendAllText($Csv, ('{0},{1},{2},{3},"{4}"' -f [DateTime]::UtcNow.ToString('o'), $boot, $s, $off, $r) + "`n", [Text.UTF8Encoding]::new($false))
    }
    if ($sw.Elapsed.TotalHours -ge $Hours) { break }
    Start-Sleep -Seconds $IntervalSeconds
} while ($true)