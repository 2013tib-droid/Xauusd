<#
.SYNOPSIS
  Pemantauan kesehatan VPS QuantLab. Read-only terhadap sistem; hanya menulis log kesehatan.

.DESCRIPTION
  Dijalankan tugas \QuantLab\Health tiap Health.IntervalMinutes (logon S4U, tanpa password tersimpan).
  Menulis satu baris JSON per run ke Logs\health\health-<yyyyMMdd>.jsonl dan ringkasan terakhir ke
  State\health-latest.json. Tidak pernah menyalakan, menghentikan atau memperbaiki apa pun:
  temuan CRIT harus ditangani owner (lihat docs/INSTALL_RUNBOOK.md §8).

  Pemeriksaan:
    disk      ruang bebas sistem dan volume data; proyeksi hari sampai penuh dari riwayat 24 jam
    jam       sumber W32Time dan offset (B22 target 0,1 dtk)
    collector proses hidup bila tugas Collector aktif dan mandat berlaku; memori <= batas; log baru
    terminal  terminal64.exe hidup bila collector diharapkan jalan
    latch     State\HALT
    reboot    reboot tertunda (Windows Update / CBS)
    journal   ukuran journal + WAL terhadap JournalBudgetMiB
  Kode keluar: 0 OK, 1 WARN, 2 CRIT.
#>
param(
    [Parameter(Mandatory = $true)][string]$ConfigPath
)
$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'QuantLabVps.psm1') -Force
$ctx = Initialize-QlContext -ConfigPath $ConfigPath
$cfg = $ctx.Config
$P = $cfg.Paths
$H = $cfg.Health
$now = Get-QlUtcNow
$checks = New-Object System.Collections.Generic.List[object]
function Add-Check([string]$name, [string]$level, [string]$detail) {
    $checks.Add([ordered]@{ check = $name; level = $level; detail = $detail })
    Write-QlLine ("[{0}] {1}: {2}" -f $level, $name, $detail)
}

# disk
$sysFree = [double](Get-QlFact 'SystemFreeGiB' { (Get-PSDrive ($env:SystemDrive.TrimEnd(':'))).Free / 1GB })
$dataLetter = $P.Data.Substring(0, 1)
$dataFree = [double](Get-QlFact 'DataFreeGiB' { (Get-PSDrive $dataLetter).Free / 1GB })
$lvl = 'OK'
if ($sysFree -lt $H.CritSystemFreeGiB) { $lvl = 'CRIT' }
Add-Check 'disk_system' $lvl ("{0:N1} GiB bebas (CRIT < {1})" -f $sysFree, $H.CritSystemFreeGiB)

$histPath = Join-QlPath $P.State 'health-disk-history.json'
$hist = @()
$prev = Read-QlJson $histPath
if ($prev) { $hist = @($prev | Where-Object { ($now - [datetime]::Parse($_.utc, [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::AdjustToUniversal)).TotalHours -le 24 }) }
$hist += [pscustomobject]@{ utc = $now.ToString('o'); data_free_gib = $dataFree }
$daysToFull = $null
if ($hist.Count -ge 2) {
    $first = $hist[0]
    $hours = ($now - [datetime]::Parse($first.utc, [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::AdjustToUniversal)).TotalHours
    $used = [double]$first.data_free_gib - $dataFree
    if ($hours -ge 1 -and $used -gt 0) { $daysToFull = $dataFree / ($used / $hours * 24) }
}
$lvl = 'OK'
if ($dataFree -lt $H.WarnDataFreeGiB) { $lvl = 'WARN' }
if (($null -ne $daysToFull) -and ($daysToFull -lt $H.WarnDaysToFull)) { $lvl = 'WARN' }
if ($dataFree -lt $H.CritDataFreeGiB) { $lvl = 'CRIT' }
$proj = 'belum cukup riwayat'
if ($null -ne $daysToFull) { $proj = ('{0:N1} hari sampai penuh' -f $daysToFull) }
Add-Check 'disk_data' $lvl ("{0:N1} GiB bebas (WARN < {1}, CRIT < {2}); {3}" -f $dataFree, $H.WarnDataFreeGiB, $H.CritDataFreeGiB, $proj)

# journal
$db = Join-QlPath $P.Data $cfg.Collector.JournalName
$jMiB = [double](Get-QlFact 'JournalMiB' { $s = 0; foreach ($f in @($db, "$db-wal", "$db-shm")) { if (Test-Path -LiteralPath $f) { $s += (Get-Item -LiteralPath $f).Length } }; $s / 1MB })
$lvl = 'OK'
if ($jMiB -gt 0.8 * $cfg.Collector.JournalBudgetMiB) { $lvl = 'WARN' }
if ($jMiB -gt 0.95 * $cfg.Collector.JournalBudgetMiB) { $lvl = 'CRIT' }
Add-Check 'journal' $lvl ("{0:N0} MiB dari anggaran {1} MiB (collector berhenti sendiri di batas)" -f $jMiB, $cfg.Collector.JournalBudgetMiB)

# jam
$clk = Get-QlClockStatus
$lvl = 'OK'
$off = 'tidak terukur'
if ($null -ne $clk.OffsetS) { $off = ('{0:+0.000;-0.000} s' -f [double]$clk.OffsetS) }
if (-not $clk.Synced) { $lvl = 'CRIT' }
elseif (($null -eq $clk.OffsetS) -or ([math]::Abs([double]$clk.OffsetS) -gt $H.MaxClockOffsetS)) { $lvl = 'WARN' }
Add-Check 'clock' $lvl ("sumber '{0}', offset {1} (target <= {2} s)" -f $clk.Source, $off, $H.MaxClockOffsetS)

# latch
$halt = Join-QlPath $P.State 'HALT'
if (Test-Path -LiteralPath $halt) {
    $hr = Read-QlJson $halt
    Add-Check 'halt_latch' 'CRIT' ("HALT terpasang: {0}" -f $hr.reason)
} else { Add-Check 'halt_latch' 'OK' 'tidak ada' }

# collector diharapkan?
$taskState = "$(Get-QlFact 'Task_Collector' { $x = Get-ScheduledTask -TaskPath '\QuantLab\' -TaskName 'Collector' -ErrorAction SilentlyContinue; if ($x) { if ("$($x.State)" -eq 'Disabled') { 'disabled' } else { 'enabled' } } else { 'missing' } })"
$mandate = Read-QlJson (Join-QlPath $P.State 'mandat-collector.json')
$mandateActive = $false
if ($mandate) {
    try {
        $f = [datetime]::Parse("$($mandate.berlaku_mulai_utc)", [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::AdjustToUniversal)
        $u = [datetime]::Parse("$($mandate.berlaku_sampai_utc)", [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::AdjustToUniversal)
        $mandateActive = ($now -ge $f) -and ($now -lt $u)
    } catch { $mandateActive = $false }
}
$expected = $cfg.Collector.Enabled -and ($taskState -eq 'enabled') -and $mandateActive -and -not (Test-Path -LiteralPath $halt)
$info = Read-QlJson (Join-QlPath $P.State 'collector.pid.json')
$cpid = 0; if ($info) { $cpid = [int]$info.pid }
$memMiB = [double](Get-QlFact 'CollectorMemoryMiB' { if ($cpid -gt 0) { $p = Get-Process -Id $cpid -ErrorAction SilentlyContinue; if ($p) { $p.WorkingSet64 / 1MB } else { -1 } } else { -1 } })
$alive = $memMiB -ge 0
if ($expected) {
    if (-not $alive) { Add-Check 'collector' 'CRIT' 'diharapkan jalan (tugas aktif, mandat berlaku) tetapi proses tidak ada' }
    elseif ($memMiB -gt $H.MaxCollectorMemoryMiB) { Add-Check 'collector' 'WARN' ("pid {0} memori {1:N0} MiB > {2}" -f $cpid, $memMiB, $H.MaxCollectorMemoryMiB) }
    else { Add-Check 'collector' 'OK' ("pid {0} memori {1:N0} MiB" -f $cpid, $memMiB) }
    $mt5 = [bool](Get-QlFact 'Mt5Running' { [bool](Get-Process terminal64 -ErrorAction SilentlyContinue) })
    if ($mt5) { Add-Check 'terminal' 'OK' 'terminal64 hidup' } else { Add-Check 'terminal' 'CRIT' 'terminal64 tidak hidup padahal collector diharapkan jalan' }
    $age = [double](Get-QlFact 'CollectorLogAgeMinutes' {
        $last = Get-ChildItem -LiteralPath (Join-QlPath $P.Logs 'collector') -Filter 'collector-*.err.log' -ErrorAction SilentlyContinue | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1
        if ($last) { ((Get-Date).ToUniversalTime() - $last.LastWriteTimeUtc).TotalMinutes } else { 99999 }
    })
    if ($age -gt $H.StaleLogMinutes) { Add-Check 'collector_log' 'WARN' ("log terakhir {0:N0} menit lalu (> {1})" -f $age, $H.StaleLogMinutes) }
    else { Add-Check 'collector_log' 'OK' ("log terakhir {0:N0} menit lalu" -f $age) }
} else {
    $d = "tidak diharapkan jalan (Enabled=$($cfg.Collector.Enabled), tugas=$taskState, mandat aktif=$mandateActive)"
    if ($alive) { Add-Check 'collector' 'WARN' "$d tetapi pid $cpid masih hidup" } else { Add-Check 'collector' 'OK' $d }
}

# reboot tertunda
$pending = [bool](Get-QlFact 'RebootPending' {
    (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired') -or
    (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending')
})
if ($pending) { Add-Check 'reboot_pending' 'WARN' 'reboot tertunda; jadwalkan di jendela perawatan Sabtu, lalu ikuti prosedur sesudah reboot' }
else { Add-Check 'reboot_pending' 'OK' 'tidak ada' }

$worst = 'OK'
foreach ($c in $checks) {
    if ($c.level -eq 'CRIT') { $worst = 'CRIT' }
    elseif ($c.level -eq 'WARN' -and $worst -ne 'CRIT') { $worst = 'WARN' }
}
$rec = [ordered]@{ utc = $now.ToString('o'); host = $env:COMPUTERNAME; status = $worst; checks = $checks }
$hdir = Join-QlPath $P.Logs 'health'
if (-not (Test-Path -LiteralPath $hdir)) { New-Item -ItemType Directory -Force -Path $hdir | Out-Null }
[IO.File]::AppendAllText((Join-QlPath $hdir ("health-{0}.jsonl" -f $now.ToString('yyyyMMdd'))), ($rec | ConvertTo-Json -Compress -Depth 5) + "`n", (New-Object System.Text.UTF8Encoding($false)))
Write-QlJsonAtomic -Path (Join-QlPath $P.State 'health-latest.json') -Object $rec
Write-QlJsonAtomic -Path $histPath -Object @($hist)
Write-QlLine "status=$worst"
switch ($worst) { 'CRIT' { exit 2 } 'WARN' { exit 1 } default { exit 0 } }
