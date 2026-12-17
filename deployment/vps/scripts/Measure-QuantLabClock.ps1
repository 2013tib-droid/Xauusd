<#
.SYNOPSIS
  Seri offset jam untuk penerimaan V1/B22. Read-only (tidak resync, tidak mengubah W32Time).

.DESCRIPTION
  Mengambil satu sampel tiap -IntervalSeconds selama -Hours jam dan menambahkannya ke CSV
  Evidence\clock-series-<host>.csv: utc, boot_utc, source, synced, offset_s.
  Aman dihentikan dan dilanjutkan (append). Jalankan lewat sesi RDP atau tugas sekali-jalan.
  V1 menuntut >= 24 jam data dengan |offset| < Time.TargetOffsetS, termasuk satu reboot terjadwal,
  dan menunggu sinkron otomatis sesudah boot (CLK-BOOT-01), bukan resync manual.
#>
param(
    [Parameter(Mandatory = $true)][string]$ConfigPath,
    [double]$Hours = 24,
    [int]$IntervalSeconds = 300
)
$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'QuantLabVps.psm1') -Force
$ctx = Initialize-QlContext -ConfigPath $ConfigPath
$cfg = $ctx.Config
if ($IntervalSeconds -lt 60) { throw 'INTERVAL_TOO_SHORT (min 60 dtk agar tidak membebani NTP publik)' }
$csv = Join-QlPath $cfg.Paths.Evidence ("clock-series-{0}.csv" -f $env:COMPUTERNAME)
if (-not (Test-Path -LiteralPath $csv)) {
    [IO.File]::WriteAllText($csv, "utc,boot_utc,source,synced,offset_s`n", (New-Object System.Text.UTF8Encoding($false)))
}
if ([double]::IsNaN($Hours) -or [double]::IsInfinity($Hours) -or $Hours -le 0) { throw 'HOURS_INVALID' }
$elapsed = [Diagnostics.Stopwatch]::StartNew()
do {
    $clk = Get-QlClockStatus
    $boot = "$(Get-QlFact 'LastBootUtc' { (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o') })"
    $off = ''
    if ($null -ne $clk.OffsetS) { $off = ([double]$clk.OffsetS).ToString('0.000000', [Globalization.CultureInfo]::InvariantCulture) }
    $src = ($clk.Source -replace '"', '""')
    $line = '{0},{1},"{2}",{3},{4}' -f (Get-QlUtcNow).ToString('o'), $boot, $src, $clk.Synced, $off
    [IO.File]::AppendAllText($csv, $line + "`n", (New-Object System.Text.UTF8Encoding($false)))
    Write-QlLine $line
    if ($ctx.Simulated -or $elapsed.Elapsed.TotalHours -ge $Hours) { break }
    Start-Sleep -Seconds $IntervalSeconds
} while ($true)
exit 0
