<#
.SYNOPSIS
  Probe CI: apakah LastBootUpTime (CIM) stabil antar-sampel dalam satu boot?

.DESCRIPTION
  Validator V1b (Test-QuantLabVpsAcceptance.ps1) menghitung reboot dari perubahan kolom boot_utc
  yang direkam Measure-QuantLabClock.ps1 lewat Win32_OperatingSystem.LastBootUpTime. Bila nilai itu
  dihitung (waktu sekarang - uptime) dan bergeser beberapa milidetik antar-query, setiap sampel
  terbaca sebagai reboot dengan boot <= sampel sebelumnya -> URUTAN_BOOT_INVALID, dan seri 24 jam
  yang sehat di VPS gagal palsu.

  Probe ini hanya membaca, kecuali langkah opsional "loncat jam" yang HANYA berjalan di runner
  GitHub Actions (GITHUB_ACTIONS=true dan QL_PROBE_ALLOW_CLOCK_STEP=1). Jangan dijalankan dengan
  flag itu di laptop owner atau VPS.
#>
param([int]$Samples = 30, [double]$IntervalSeconds = 1.0, [string]$Out = 'boot-probe.json')
$ErrorActionPreference = 'Stop'

function Read-Boot {
    $os = Get-CimInstance Win32_OperatingSystem
    $evt = Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-Kernel-General'; Id = 12 } -MaxEvents 1 -ErrorAction SilentlyContinue
    [pscustomobject]@{
        utc       = [DateTime]::UtcNow.ToString('o')
        cim_boot  = $os.LastBootUpTime.ToUniversalTime().ToString('o')
        event12   = if ($evt) { $evt.TimeCreated.ToUniversalTime().ToString('o') } else { $null }
        tick_boot = ([DateTime]::UtcNow - [TimeSpan]::FromMilliseconds([Environment]::TickCount64)).ToString('o')
    }
}

function Spread($rows, $field) {
    $values = @($rows | ForEach-Object { $_.$field } | Where-Object { $_ })
    if ($values.Count -eq 0) { return $null }
    $ticks = @($values | ForEach-Object { [DateTimeOffset]::Parse($_, [Globalization.CultureInfo]::InvariantCulture).UtcTicks })
    [pscustomobject]@{
        distinct  = @($values | Select-Object -Unique).Count
        spread_ms = (($ticks | Measure-Object -Maximum).Maximum - ($ticks | Measure-Object -Minimum).Minimum) / 10000.0
    }
}

$steady = @(1..$Samples | ForEach-Object { Read-Boot; Start-Sleep -Milliseconds ([int]($IntervalSeconds * 1000)) })
$result = [ordered]@{
    os = [Environment]::OSVersion.VersionString
    steady = [ordered]@{ cim_boot = Spread $steady 'cim_boot'; event12 = Spread $steady 'event12'; tick_boot = Spread $steady 'tick_boot' }
    stepped = $null
    rows = $steady
}

$result | ConvertTo-Json -Depth 6 | Set-Content -Encoding UTF8 $Out
$result.steady | ConvertTo-Json -Depth 4
if ($env:GITHUB_ACTIONS -eq 'true' -and $env:QL_PROBE_ALLOW_CLOCK_STEP -eq '1') {
    # Hanya runner sekali pakai: loncatkan jam +2 s lalu kembalikan.
    $before = Read-Boot
    Set-Date -Adjust ([TimeSpan]::FromSeconds(2)) | Out-Null
    $after = Read-Boot
    Set-Date -Adjust ([TimeSpan]::FromSeconds(-2)) | Out-Null
    $restored = Read-Boot
    $result.stepped = @($before, $after, $restored)
}

$result | ConvertTo-Json -Depth 6 | Set-Content -Encoding UTF8 $Out
$result.steady | ConvertTo-Json -Depth 4
if ($result.stepped) { $result.stepped | Format-Table -AutoSize | Out-String -Width 200 }
