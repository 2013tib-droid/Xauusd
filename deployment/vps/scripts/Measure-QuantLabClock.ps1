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
    [int]$IntervalSeconds = 300,
    [switch]$Lanjut
)
$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'QuantLabVps.psm1') -Force
$ctx = Initialize-QlContext -ConfigPath $ConfigPath
$cfg = $ctx.Config
if ($IntervalSeconds -lt 60) { throw 'INTERVAL_TOO_SHORT (min 60 dtk agar tidak membebani NTP publik)' }
$csv = Join-QlPath $cfg.Paths.Evidence ("clock-series-{0}.csv" -f $env:COMPUTERNAME)
function Write-ResumeLog([string]$Message, [datetime]$At = (Get-QlUtcNow)) {
    [IO.File]::AppendAllText("$csv.lanjut.log", $At.ToString('o') + " $Message" + [Environment]::NewLine)
}

function Format-ResumeOffset($Value) {
    if ($null -eq $Value) { return 'OFFSET_UNMEASURED' }
    return ([double]$Value).ToString('R', [Globalization.CultureInfo]::InvariantCulture)
}

function Assert-ResumeTime([datetime]$Now) {
    if ($Now -gt $deadline -or $elapsed.Elapsed.TotalSeconds -gt $budget) {
        throw "TIMEOUT_600S deadline=$($deadline.ToString('o'))"
    }
}

function Wait-ResumeClock {
    do {
        Assert-ResumeTime (Get-QlUtcNow)
        # Hanya query lokal selama menunggu, tanpa stripchart berulang.
        $probe = Get-QlClockStatus -StatusOnly
        Write-ResumeLog "CHECK source=$($probe.Source) LI=$($probe.Leap) synced=$($probe.Synced)"
        $now = Get-QlUtcNow
        Assert-ResumeTime $now
        if ($probe.Synced) { return }
        $remaining = [Math]::Min(($deadline - $now).TotalSeconds, ($budget - $elapsed.Elapsed.TotalSeconds))
        if ($remaining -le 0) { throw 'TIMEOUT_600S' }
        Start-Sleep -Milliseconds ([int][Math]::Ceiling(1000 * [Math]::Min(2.0, $remaining)))
    } while ($true)
}

if ($Lanjut -and -not (Test-Path -LiteralPath $csv -PathType Leaf)) { throw 'RESUME_CSV_MISSING' }
if (-not (Test-Path -LiteralPath $csv)) {
    [IO.File]::WriteAllText($csv, "utc,boot_utc,source,synced,offset_s`n", (New-Object System.Text.UTF8Encoding($false)))
}
if ([double]::IsNaN($Hours) -or [double]::IsInfinity($Hours) -or $Hours -le 0) { throw 'HOURS_INVALID' }
$elapsed = [Diagnostics.Stopwatch]::StartNew()
try {
    if ($Lanjut) {
        $last = Import-Csv -LiteralPath $csv | Select-Object -Last 1
        if ($last.utc -notmatch '(Z|[+]00:00)$') { throw 'RESUME_LAST_UTC_INVALID' }
        $previous = [DateTimeOffset]::Parse($last.utc).UtcDateTime
        $deadline = $previous.AddSeconds(600)
        $started = Get-QlUtcNow
        $budgetTicks = [Math]::Min([TimeSpan]::FromSeconds(600).Ticks, ($deadline - $started).Ticks)
        $budget = [TimeSpan]::FromTicks($budgetTicks).TotalSeconds
        Write-ResumeLog "START last=$($last.utc) deadline=$($deadline.ToString('o')) budget_ticks=$budgetTicks" $started
        if ($started -lt $previous) { throw 'RESUME_CLOCK_ROLLBACK' }
        Wait-ResumeClock
    }
    $boot = Get-QlSeriesBootUtc
    do {
        $clk = Get-QlClockStatus
        if ($Lanjut) {
            Write-ResumeLog "RECHECK source=$($clk.Source) LI=$($clk.Leap) synced=$($clk.Synced) boot=$boot offset_s=$(Format-ResumeOffset $clk.OffsetS)"
            Assert-ResumeTime (Get-QlUtcNow)
            if (-not $clk.Synced) { throw 'RESUME_SYNC_LOST' }
        }
        # Pertahankan status asli. Hanya ulangi offset yang tidak terukur ke peer pertama.
        $peer = (($cfg.Time.NtpServers -split '\s+')[0] -split ',')[0]
        $off = 'OFFSET_UNMEASURED'
        for ($attempt = 1; $attempt -le 2 -and $null -eq $clk.OffsetS; $attempt++) {
            $msg = '{0} OFFSET_UNMEASURED peer={1} attempt={2}' -f (Get-QlUtcNow).ToString('o'), $peer, $attempt
            [IO.File]::AppendAllText("$csv.errors.log", $msg + "`n")
            Write-QlLine $msg
            if ($attempt -eq 1) {
                if ($Lanjut -and ((($deadline - (Get-QlUtcNow)).TotalSeconds -le 60) -or
                    ($budget - $elapsed.Elapsed.TotalSeconds -le 60))) { throw 'TIMEOUT_600S retry' }
                if (-not $ctx.Simulated) { Start-Sleep -Seconds 60 }
                if ($Lanjut) { Assert-ResumeTime (Get-QlUtcNow) }
                $clk.OffsetS = Get-QlClockOffset -Peer $peer
                if ($Lanjut) {
                    Write-ResumeLog "RETRY_OFFSET peer=$peer offset_s=$(Format-ResumeOffset $clk.OffsetS)"
                    $retry = Get-QlClockStatus -StatusOnly
                    Write-ResumeLog "RETRY source=$($retry.Source) LI=$($retry.Leap) synced=$($retry.Synced)"
                    Assert-ResumeTime (Get-QlUtcNow)
                    if (-not $retry.Synced) { throw 'RESUME_SYNC_LOST' }
                    $clk.Source = $retry.Source
                }
            }
        }
        if ($null -ne $clk.OffsetS) { $off = ([double]$clk.OffsetS).ToString('0.000000', [Globalization.CultureInfo]::InvariantCulture) }
        $src = ($clk.Source -replace '"', '""')
        if ($Lanjut) {
            $confirmedBoot = Get-QlSeriesBootUtc
            Write-ResumeLog "BOOT_CONFIRM boot=$confirmedBoot offset_csv=$off"
            if ($confirmedBoot -ne $boot) { throw 'RESUME_BOOT_CHANGED' }
        }
        $stamp = Get-QlUtcNow
        if ($Lanjut) {
            Assert-ResumeTime $stamp
            if ($stamp -le $previous) { throw 'RESUME_UTC_INVALID' }
        }
        $line = '{0},{1},"{2}",{3},{4}' -f $stamp.ToString('o'), $boot, $src, $clk.Synced, $off
        [IO.File]::AppendAllText($csv, $line + "`n", (New-Object System.Text.UTF8Encoding($false)))
        if ($Lanjut) {
            # Catat juga penulisan terlambat. Jangan menghapus baris atau memulai ulang stopwatch.
            $completed = Get-QlUtcNow
            $elapsedTicks = $elapsed.Elapsed.Ticks
            Write-ResumeLog "APPEND utc=$($stamp.ToString('o')) boot=$boot elapsed_ticks=$elapsedTicks" $completed
            $violations = @()
            if ($completed -gt $deadline) { $violations += 'TIMEOUT_600S_UTC' }
            if ($elapsedTicks -gt $budgetTicks) { $violations += 'TIMEOUT_600S_MONOTONIC' }
            if ($stamp -lt $started -or $completed -lt $stamp) { $violations += 'RESUME_CLOCK_ROLLBACK' }
            if ($violations.Count) { throw ($violations -join ' ') }
            $Lanjut = $false
        }
        Write-QlLine $line
        if ($ctx.Simulated -or $elapsed.Elapsed.TotalHours -ge $Hours) { break }
        Start-Sleep -Seconds $IntervalSeconds
    } while ($true)
} catch {
    if ($Lanjut) { Write-ResumeLog "FAIL $($_.Exception.Message)" }
    throw
}
exit 0
