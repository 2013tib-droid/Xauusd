<#
.SYNOPSIS
  Penghentian layanan QuantLab di VPS. DRY-RUN DEFAULT. Tidak pernah menghapus data atau bukti.

.DESCRIPTION
  Urutan dengan -Apply:
    1. Nonaktifkan tugas \QuantLab\Collector (dan \QuantLab\MT5Terminal bila -IncludeTerminal) agar
       tidak ada restart otomatis atau start saat logon berikutnya.
    2. Kirim Ctrl+C ke proses collector (PID di State\collector.pid.json). Collector menangani SIGINT
       dengan membatalkan permintaan dan menutup journal secara rapi.
    3. Tunggu Collector.StopTimeoutSeconds. Bila masih hidup: hentikan paksa dan catat HARD_STOP.
       Journal SQLite tetap konsisten (checkpoint atomik), tetapi hard stop dicatat sebagai penyimpangan.
    4. -IncludeTerminal: tutup terminal MT5 (CloseMainWindow, lalu paksa sesudah 30 detik).
    5. -Latch: pasang State\HALT agar collector tidak bisa jalan sampai owner menghapusnya.
  Tugas Health dan LogRotate tetap jalan (monitoring berlanjut). -All menonaktifkan semuanya.

  Perilaku Ctrl+C lintas konsol di Windows Server: NOT VERIFIED NATIVE (diuji sintetis saja).
#>
param(
    [Parameter(Mandatory = $true)][string]$ConfigPath,
    [switch]$Apply,
    [switch]$IncludeTerminal,
    [switch]$Latch,
    [switch]$All,
    [string]$Reason = 'owner-request'
)
$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'QuantLabVps.psm1') -Force
$ctx = Initialize-QlContext -ConfigPath $ConfigPath -Apply:$Apply
$cfg = $ctx.Config
$P = $cfg.Paths

$names = @('Collector')
if ($IncludeTerminal -or $All) { $names += 'MT5Terminal' }
if ($All) { $names += @('Health', 'LogRotate') }

foreach ($n in $names) {
    $tn = $n
    Invoke-QlStep -Id 'T01' -Name "tugas \QuantLab\$tn nonaktif" -Test {
        $s = "$(Get-QlFact "Task_$tn" { $x = Get-ScheduledTask -TaskPath '\QuantLab\' -TaskName $tn -ErrorAction SilentlyContinue; if ($x) { if ("$($x.State)" -eq 'Disabled') { 'disabled' } else { 'enabled' } } else { 'missing' } })"
        ($s -eq 'disabled') -or ($s -eq 'missing')
    } -Change {
        Disable-ScheduledTask -TaskPath '\QuantLab\' -TaskName $tn | Out-Null
        Add-QlHistory -Event 'task-disabled' -Data @{ task = $tn; reason = $Reason }
    } | Out-Null
}

$pidFile = Join-QlPath $P.State 'collector.pid.json'
$info = Read-QlJson $pidFile
$cpid = 0
if ($info) { $cpid = [int]$info.pid }
function Test-CollectorGone {
    if ($cpid -le 0) { return $true }
    $alive = [bool](Get-QlFact 'CollectorAlive' { [bool](Get-Process -Id $cpid -ErrorAction SilentlyContinue) })
    return (-not $alive)
}

Invoke-QlStep -Id 'T02' -Name "collector berhenti (pid $cpid; Ctrl+C lalu tunggu $($cfg.Collector.StopTimeoutSeconds) dtk, paksa bila perlu)" -Test { Test-CollectorGone } -Change {
    # Ctrl+C dikirim dari proses PowerShell terpisah yang menumpang ke konsol collector.
    $helper = @"
Add-Type -Namespace QlNative -Name Con -MemberDefinition '
[DllImport("kernel32.dll", SetLastError=true)] public static extern bool AttachConsole(uint p);
[DllImport("kernel32.dll", SetLastError=true)] public static extern bool FreeConsole();
[DllImport("kernel32.dll")] public static extern bool SetConsoleCtrlHandler(System.IntPtr h, bool add);
[DllImport("kernel32.dll")] public static extern bool GenerateConsoleCtrlEvent(uint e, uint g);'
[QlNative.Con]::FreeConsole() | Out-Null
if (-not [QlNative.Con]::AttachConsole($cpid)) { exit 3 }
[QlNative.Con]::SetConsoleCtrlHandler([System.IntPtr]::Zero, `$true) | Out-Null
[QlNative.Con]::GenerateConsoleCtrlEvent(0, 0) | Out-Null
Start-Sleep -Seconds 2
exit 0
"@
    $enc = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($helper))
    $h = Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -ArgumentList '-NoProfile', '-NonInteractive', '-EncodedCommand', $enc -WindowStyle Hidden -Wait -PassThru
    $deadline = (Get-Date).AddSeconds([int]$cfg.Collector.StopTimeoutSeconds)
    while ((Get-Date) -lt $deadline -and (Get-Process -Id $cpid -ErrorAction SilentlyContinue)) { Start-Sleep -Seconds 1 }
    if (Get-Process -Id $cpid -ErrorAction SilentlyContinue) {
        Stop-Process -Id $cpid -Force
        Add-QlHistory -Event 'collector-hard-stop' -Data @{ pid = $cpid; ctrl_c_helper_exit = $h.ExitCode; reason = $Reason }
        Write-QlLine "[INFO]    HARD_STOP pid $cpid (Ctrl+C tidak menghentikan dalam batas waktu; helper exit $($h.ExitCode))"
    } else {
        Add-QlHistory -Event 'collector-graceful-stop' -Data @{ pid = $cpid; reason = $Reason }
    }
} | Out-Null

if ($IncludeTerminal -or $All) {
    Invoke-QlStep -Id 'T03' -Name 'terminal MT5 tertutup' -Test { -not [bool](Get-QlFact 'Mt5Running' { [bool](Get-Process terminal64 -ErrorAction SilentlyContinue) }) } -Change {
        Get-Process terminal64 -ErrorAction SilentlyContinue | ForEach-Object { $_.CloseMainWindow() | Out-Null }
        $deadline = (Get-Date).AddSeconds(30)
        while ((Get-Date) -lt $deadline -and (Get-Process terminal64 -ErrorAction SilentlyContinue)) { Start-Sleep -Seconds 1 }
        Get-Process terminal64 -ErrorAction SilentlyContinue | Stop-Process -Force
        Add-QlHistory -Event 'terminal-closed' -Data @{ reason = $Reason }
    } | Out-Null
}

if ($Latch) {
    $halt = Join-QlPath $P.State 'HALT'
    Invoke-QlStep -Id 'T04' -Name "latch HALT terpasang ($halt)" -Test { Test-Path -LiteralPath $halt } -Change {
        Write-QlJsonAtomic -Path $halt -Object ([ordered]@{ utc = (Get-QlUtcNow).ToString('o'); reason = $Reason; cleared_by = '' })
    } | Out-Null
}

exit (Complete-QlRun -Title 'Stop')
