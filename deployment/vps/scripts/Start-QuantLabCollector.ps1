<#
.SYNOPSIS
  Pembungkus ber-gate untuk collector yang SUDAH ADA (xauusd.realtime.market_data.tick_capture mt5-batch).

.DESCRIPTION
  Tidak ada implementasi collector baru di sini. Skrip ini hanya memutuskan BOLEH TIDAKNYA collector
  dijalankan, lalu memanggil CLI yang ada dengan argumen dari config.

  Gate (semua wajib; gagal satu = MENOLAK dengan exit 0 agar Task Scheduler tidak mengulang):
    1. Collector.Enabled di config.
    2. Tidak ada latch State\HALT (dipasang sesudah fault jam atau oleh owner).
    3. State\current.json ada; worktree pada SHA itu, bersih.
    4. Mandat tertulis State\mandat-collector.json: berlaku sekarang, SHA = current, simbol dan
       environment sama dengan config.
    5. Reboot sesudah mandat mulai berlaku hanya boleh bila mandat menyatakan restart_sesudah_reboot
       (protokol V6: reboot tidak menyalakan collector diam-diam).
    6. Terminal MT5 berjalan (dibuka owner atau tugas MT5Terminal).
    7. Jam: W32Time tersinkron NTP dan |offset| <= Time.TargetOffsetS. Menunggu sampai
       Collector.ClockWaitMinutes (CLK-BOOT-01: tunggu sinkron, bukan resync paksa), lalu menolak.
    8. Ruang bebas volume data >= Collector.MinFreeMiB.
    9. Journal tidak berstatus clock_trust UNTRUSTED. Bila UNTRUSTED, latch HALT dipasang.

  Tanpa -Apply hanya mencetak keputusan dan perintah yang akan dijalankan.
  Sesudah collector keluar dengan galat, journal diperiksa lagi; UNTRUSTED = latch HALT.
  Keluaran collector ditulis ke Logs\collector\collector-<utc>.log (stdout) dan .err.log (stderr).
#>
param(
    [Parameter(Mandatory = $true)][string]$ConfigPath,
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'QuantLabVps.psm1') -Force
# Pembungkus ini tidak mengubah konfigurasi sistem; -Apply hanya berarti "benar-benar menjalankan".
# Konteks tetap dibuat dry-run agar Invoke-QlStep tidak dipakai di sini.
$ctx = Initialize-QlContext -ConfigPath $ConfigPath
$cfg = $ctx.Config
$P = $cfg.Paths
$C = $cfg.Collector
$logDir = Join-QlPath $P.Logs 'collector'
if (-not (Test-Path -LiteralPath $logDir)) { New-Item -ItemType Directory -Force -Path $logDir | Out-Null }
$halt = Join-QlPath $P.State 'HALT'
$pidFile = Join-QlPath $P.State 'collector.pid.json'

function Write-Decision([string]$code, [string]$detail) {
    $rec = [ordered]@{ utc = (Get-QlUtcNow).ToString('o'); code = $code; detail = $detail; apply = [bool]$Apply; simulated = $ctx.Simulated }
    $line = $rec | ConvertTo-Json -Compress
    [IO.File]::AppendAllText((Join-QlPath $logDir 'wrapper.jsonl'), $line + "`n", (New-Object System.Text.UTF8Encoding($false)))
    Write-QlLine "[$code] $detail"
}
function Refuse([string]$code, [string]$detail) {
    Write-Decision $code $detail
    exit 0
}
function Set-Halt([string]$reason) {
    $obj = [ordered]@{ utc = (Get-QlUtcNow).ToString('o'); reason = $reason; cleared_by = '' }
    if ($Apply -and -not $ctx.Simulated) { Write-QlJsonAtomic -Path $halt -Object $obj }
    Write-Decision 'HALT_LATCHED' $reason
}
function Get-JournalTrust([string]$venvPy, [string]$db) {
    return "$(Get-QlFact 'JournalClockTrust' {
        if (-not (Test-Path -LiteralPath $db)) { 'missing' }
        else {
            # Tanpa tanda kutip ganda: PowerShell 5.1 merusak kutip ganda di argumen program native.
            $code = "import sqlite3,sys,pathlib`ntry:`n  c=sqlite3.connect(pathlib.Path(sys.argv[1]).resolve().as_uri()+'?mode=ro',uri=True)`n  r=c.execute('SELECT 1 FROM clock_trust WHERE status=?',('UNTRUSTED',)).fetchone()`n  print('UNTRUSTED' if r else 'OK')`nexcept sqlite3.Error:`n  print('ERROR')"
            (& $venvPy -c $code $db).Trim()
        }
    })"
}
function Parse-Utc([string]$s) {
    return [datetime]::Parse($s, [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::AdjustToUniversal -bor [Globalization.DateTimeStyles]::AssumeUniversal)
}

# 1-2
if (-not $C.Enabled) { Refuse 'COLLECTOR_DISABLED' 'Collector.Enabled = false di config' }
if (Test-Path -LiteralPath $halt) { Refuse 'HALT_PRESENT' "latch $halt ada; owner memeriksa penyebab dan menghapusnya secara tertulis sebelum collector boleh jalan" }

# 3
$cur = Get-QlCurrent
if (-not $cur -or "$($cur.sha)" -notmatch '^[0-9a-f]{40}$') { Refuse 'NO_CURRENT_DEPLOYMENT' 'State\current.json tidak ada atau tidak sah' }
$head = "$(Get-QlFact 'WorktreeHead' { (git -C $cur.worktree rev-parse HEAD 2>$null).Trim() })"
$dirty = [bool](Get-QlFact 'WorktreeDirty' { [bool](git -C $cur.worktree status --porcelain --untracked-files=no 2>$null) })
if ($cur.sha -ne $cfg.Candidate.Sha -or $cur.worktree -ne (Join-QlPath $P.Worktrees (Get-QlShaShort $cur.sha)) -or
    $cur.venv -ne (Join-QlPath $P.Venvs (Get-QlShaShort $cur.sha))) { Refuse 'DEPLOYMENT_MISMATCH' 'current.json berbeda dari kandidat' }
if ($head -ne $cur.sha -or $dirty) { Refuse 'WORKTREE_MISMATCH' "HEAD '$head' vs current '$($cur.sha)', kotor=$dirty" }

# 4
$mandatePath = Join-QlPath $P.State 'mandat-collector.json'
$m = Read-QlJson $mandatePath
if (-not $m) { Refuse 'NO_MANDATE' "mandat tertulis $mandatePath tidak ada" }
$now = Get-QlUtcNow
try {
    $from = Parse-Utc "$($m.berlaku_mulai_utc)"
    $until = Parse-Utc "$($m.berlaku_sampai_utc)"
} catch { Refuse 'MANDATE_INVALID' 'berlaku_mulai_utc/berlaku_sampai_utc tidak terbaca' }
if (-not "$($m.mandat_id)") { Refuse 'MANDATE_INVALID' 'mandat_id kosong' }
if ($now -lt $from -or $now -ge $until) { Refuse 'MANDATE_NOT_ACTIVE' ("mandat {0} berlaku {1:o} s.d. {2:o}; sekarang {3:o}" -f $m.mandat_id, $from, $until, $now) }
if ("$($m.sha)" -ne "$($cur.sha)") { Refuse 'MANDATE_SHA_MISMATCH' "mandat untuk '$($m.sha)', deployment aktif '$($cur.sha)'" }
if ("$($m.symbol)" -ne "$($C.Symbol)" -or "$($m.environment)" -ne "$($C.Environment)") { Refuse 'MANDATE_SCOPE_MISMATCH' "mandat $($m.symbol)/$($m.environment) vs config $($C.Symbol)/$($C.Environment)" }

# 5
$bootRaw = "$(Get-QlFact 'LastBootUtc' { (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o') })"
$boot = Parse-Utc $bootRaw
if ($boot -gt $from -and -not ($m.restart_sesudah_reboot -is [bool] -and $m.restart_sesudah_reboot)) {
    Refuse 'REBOOT_REQUIRES_MANDATE_RENEWAL' ("boot {0:o} sesudah mandat mulai {1:o}; mandat tidak mengizinkan restart sesudah reboot" -f $boot, $from)
}

# 6
$mt5 = [bool](Get-QlFact 'Mt5Running' { [bool](Get-Process terminal64 -ErrorAction SilentlyContinue) })
if (-not $mt5) { Refuse 'MT5_NOT_RUNNING' 'terminal64.exe tidak berjalan di sesi ini' }

# 7
$deadline = $now.AddMinutes([double]$C.ClockWaitMinutes)
while ($true) {
    $clk = Get-QlClockStatus
    $okClock = $clk.Synced -and ($null -ne $clk.OffsetS) -and ([math]::Abs([double]$clk.OffsetS) -le [double]$cfg.Time.TargetOffsetS)
    if ($okClock) { break }
    if ($ctx.Simulated -or (Get-QlUtcNow) -ge $deadline) {
        Refuse 'CLOCK_NOT_READY' ("sumber '{0}', offset {1} s, target <= {2} s, menunggu sampai {3} menit" -f $clk.Source, $clk.OffsetS, $cfg.Time.TargetOffsetS, $C.ClockWaitMinutes)
    }
    Start-Sleep -Seconds 30
}

# 8
$dataLetter = $P.Data.Substring(0, 1)
$freeMiB = [double](Get-QlFact 'DataFreeMiB' { (Get-PSDrive $dataLetter).Free / 1MB })
if ($freeMiB -lt [double]$C.MinFreeMiB) { Refuse 'DISK_LOW' ("volume data bebas {0:N0} MiB < {1} MiB" -f $freeMiB, $C.MinFreeMiB) }

# 9
$venvPy = Join-QlPath $cur.venv 'Scripts\python.exe'
$db = Join-QlPath $P.Data $C.JournalName
$trust = Get-JournalTrust $venvPy $db
if ($trust -eq 'UNTRUSTED') {
    Set-Halt "journal $db berstatus clock_trust UNTRUSTED; investigasi jam sebelum relaunch (docs/PHASE_05C_WINDOWS_DEPLOYMENT.md)"
    exit 0
}

if ($trust -notin @('OK', 'missing')) { Refuse 'JOURNAL_CHECK_FAILED' 'status jam journal tidak terbaca' }
# Selama menunggu NTP, waktu bisa berubah dan owner bisa mencabut mandat.
$now = Get-QlUtcNow
if ($now -lt $from -or $now -ge $until) { Refuse 'MANDATE_NOT_ACTIVE' 'waktu di luar mandat sesudah pemeriksaan jam' }
if (Test-Path -LiteralPath $halt) { Refuse 'HALT_PRESENT' 'HALT sebelum start' }
if ((Read-QlJson $mandatePath | ConvertTo-Json -Compress) -ne ($m | ConvertTo-Json -Compress)) {
    Refuse 'MANDATE_CHANGED' 'mandat berubah sebelum start'
}

$argsList = @('-m', 'xauusd.realtime.market_data.tick_capture', 'mt5-batch',
    '--db', $db, '--symbol', $C.Symbol, '--environment', $C.Environment,
    '--poll-seconds', ([string]::Format([Globalization.CultureInfo]::InvariantCulture, '{0}', $C.PollSeconds)),
    '--reattest-seconds', "$($C.ReattestSeconds)",
    '--min-free-mib', "$($C.MinFreeMiB)", '--journal-budget-mib', "$($C.JournalBudgetMiB)")
$cmdText = '"{0}" {1}' -f $venvPy, (($argsList | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -join ' ')

if (-not $Apply -or $ctx.Simulated) {
    Write-Decision 'WOULD_START' ("mandat {0}; perintah: {1}" -f $m.mandat_id, $cmdText)
    exit 0
}

$stamp = (Get-QlUtcNow).ToString('yyyyMMddTHHmmssZ')
$out = Join-QlPath $logDir "collector-$stamp.log"
$err = Join-QlPath $logDir "collector-$stamp.err.log"
# Konsol sendiri (tanpa -NoNewWindow) agar Stop-QuantLabServices bisa mengirim Ctrl+C hanya ke collector.
$quoted = $argsList | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }
$proc = Start-Process -FilePath $venvPy -ArgumentList $quoted -WorkingDirectory $cur.worktree -RedirectStandardOutput $out -RedirectStandardError $err -PassThru
Write-QlJsonAtomic -Path $pidFile -Object ([ordered]@{ pid = $proc.Id; started_utc = (Get-QlUtcNow).ToString('o'); sha = $cur.sha; mandat_id = "$($m.mandat_id)"; stdout = $out; stderr = $err })
Write-Decision 'STARTED' ("pid {0}, mandat {1}, log {2}" -f $proc.Id, $m.mandat_id, $out)
$proc.WaitForExit()
$exitCode = $proc.ExitCode
Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
Write-Decision 'COLLECTOR_EXITED' "exit $exitCode"
if ($exitCode -ne 0) {
    if ((Get-JournalTrust $venvPy $db) -eq 'UNTRUSTED') {
        Set-Halt "collector berhenti dengan exit $exitCode dan journal UNTRUSTED"
        exit 0
    }
}
exit $exitCode
