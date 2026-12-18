<#
.SYNOPSIS
  Uji jalur -Apply Stop-QuantLabServices.ps1 di runner Windows hosted (emergency stop + latch HALT).

.DESCRIPTION
  Tes pytest hanya menjalankan Stop dalam simulasi/dry-run. Skrip ini menjalankan -Apply sungguhan,
  tetapi HANYA terhadap objek milik tes di runner sekali pakai:
    * tugas \QuantLab\Collector dummy (aksi cmd /c exit 0, trigger AtLogon), dihapus di akhir;
    * "collector" dummy = python.exe di konsol sendiri, PID di State\collector.pid.json;
    * config sementara dengan semua Paths di folder temp.
  Skenario:
    A. dummy menangani Ctrl+C -> harus berhenti rapi (collector-graceful-stop), tugas nonaktif, HALT ada,
       lalu Start-QuantLabCollector menolak HALT_PRESENT.
    B. dummy mengabaikan Ctrl+C -> harus dihentikan paksa dan tercatat collector-hard-stop.
  Hasil di sini = bukti hosted Windows Server 2022, BUKAN bukti VPS-native (DEP-C-02 tetap perlu V8).
  Menolak berjalan di luar GitHub Actions agar tidak pernah menyentuh tugas \QuantLab\ milik owner.
#>
param([string]$Python = 'python', [int]$StopTimeoutSeconds = 15)
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true') { throw 'CI_ONLY: skrip ini hanya untuk runner GitHub Actions sekali pakai' }

$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$scripts = Join-Path $repo 'deployment\vps\scripts'
$tmp = Join-Path $env:RUNNER_TEMP ("ql-estop-" + [Guid]::NewGuid().ToString('N').Substring(0, 8))
$paths = [ordered]@{}
foreach ($k in 'Root', 'Repo', 'Worktrees', 'Venvs', 'Python', 'Downloads', 'State', 'Logs', 'Evidence', 'Data') {
    $paths[$k] = Join-Path $tmp $k.ToLower()
    New-Item -ItemType Directory -Force -Path $paths[$k] | Out-Null
}
$text = [IO.File]::ReadAllText((Join-Path $repo 'deployment\vps\config\vps.config.example.psd1'))
foreach ($k in $paths.Keys) {
    $text = $text -replace "(\n\s+$k\s+= )'[^']*'", ('$1' + "'" + $paths[$k] + "'")
}
$text = $text.Replace('StopTimeoutSeconds = 60', "StopTimeoutSeconds = $StopTimeoutSeconds")
$cfg = Join-Path $tmp 'vps.config.psd1'
[IO.File]::WriteAllText($cfg, $text)

$dummy = Join-Path $tmp 'dummy_collector.py'
@'
import pathlib, signal, sys, time
marker, mode = pathlib.Path(sys.argv[1]), sys.argv[2]
if mode == "ignore":
    signal.signal(signal.SIGINT, signal.SIG_IGN)
marker.write_text("started")
try:
    while True:
        time.sleep(0.2)
except KeyboardInterrupt:
    marker.write_text("graceful")
    sys.exit(0)
'@ | Set-Content -Encoding ASCII $dummy

$fail = 0
$started = New-Object System.Collections.Generic.List[object]
function Check([bool]$ok, [string]$what) {
    if ($ok) { Write-Host "LULUS  $what" } else { Write-Host "GAGAL  $what"; $script:fail++ }
}
function Get-Riwayat {
    # Bukan "History": alias bawaan history (Get-History) didahulukan dari fungsi.
    # Selalu satu string: -match atas array mengembalikan array, bukan bool.
    $h = Join-Path $paths.State 'deploy-history.jsonl'
    if (Test-Path $h) { return [string]::Join("`n", [string[]]@(Get-Content -LiteralPath $h)) }
    return ''
}

function Start-Dummy([string]$mode) {
    $marker = Join-Path $tmp "marker-$mode.txt"
    $p = Start-Process -FilePath $Python -ArgumentList "`"$dummy`"", "`"$marker`"", $mode -PassThru
    $script:started.Add($p)
    $deadline = (Get-Date).AddSeconds(30)
    while (-not (Test-Path $marker) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 200 }
    if (-not (Test-Path $marker)) { throw "dummy $mode tidak mulai" }
    [IO.File]::WriteAllText((Join-Path $paths.State 'collector.pid.json'), (@{ pid = $p.Id } | ConvertTo-Json -Compress))
    return @{ Process = $p; Marker = $marker }
}

$action = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c exit 0'
$trigger = New-ScheduledTaskTrigger -AtLogOn
Register-ScheduledTask -TaskPath '\QuantLab\' -TaskName 'Collector' -Action $action -Trigger $trigger -Force | Out-Null
try {
    # ---- A: Ctrl+C lintas konsol -> berhenti rapi
    $a = Start-Dummy 'graceful'
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts 'Stop-QuantLabServices.ps1') `
        -ConfigPath $cfg -Apply -IncludeTerminal -Latch -Reason 'CI-estop-A'
    $code = $LASTEXITCODE
    Check ($code -eq 0) "A: Stop -Apply exit 0 (dapat $code)"
    Check ("$((Get-ScheduledTask -TaskPath '\QuantLab\' -TaskName 'Collector').State)" -eq 'Disabled') 'A: tugas \QuantLab\Collector nonaktif'
    Check ($a.Process.HasExited) 'A: proses collector berhenti'
    Check ((Get-Content $a.Marker -Raw).Trim() -eq 'graceful') 'A: collector menerima Ctrl+C dan keluar rapi (DEP-C-02 hosted)'
    Check ((Get-Riwayat) -match 'collector-graceful-stop') 'A: riwayat collector-graceful-stop'
    Check ((Get-Riwayat) -notmatch 'collector-hard-stop') 'A: tanpa hard stop'
    Check (Test-Path (Join-Path $paths.State 'HALT')) 'A: latch HALT terpasang'

    # Start-QuantLabCollector harus menolak karena HALT (Enabled dipaksa true di salinan config).
    $cfgOn = Join-Path $tmp 'vps.config.enabled.psd1'
    [IO.File]::WriteAllText($cfgOn, ([IO.File]::ReadAllText($cfg) -replace '(Collector = @\{[^}]*?Enabled\s+= )\$false', '$1$true'))
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts 'Start-QuantLabCollector.ps1') -ConfigPath $cfgOn -Apply
    $wrapper = Get-Content (Join-Path $paths.Logs 'collector\wrapper.jsonl') -Raw
    Check ($wrapper -match '"code":"HALT_PRESENT"') 'A: Start-QuantLabCollector -Apply menolak HALT_PRESENT'

    # Idempoten: Stop kedua tidak mengubah apa pun.
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts 'Stop-QuantLabServices.ps1') -ConfigPath $cfg -Latch
    Check ($LASTEXITCODE -eq 0) "A: dry-run sesudahnya exit 0 (dapat $LASTEXITCODE)"

    # ---- B: Ctrl+C diabaikan -> hard stop tercatat
    Remove-Item (Join-Path $paths.State 'HALT')
    Enable-ScheduledTask -TaskPath '\QuantLab\' -TaskName 'Collector' | Out-Null
    $b = Start-Dummy 'ignore'
    $t0 = Get-Date
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $scripts 'Stop-QuantLabServices.ps1') `
        -ConfigPath $cfg -Apply -Reason 'CI-estop-B'
    $code = $LASTEXITCODE
    $took = ((Get-Date) - $t0).TotalSeconds
    Check ($code -eq 0) "B: Stop -Apply exit 0 (dapat $code)"
    Check ($b.Process.HasExited) 'B: proses yang mengabaikan Ctrl+C tetap dihentikan'
    Check ((Get-Riwayat) -match 'collector-hard-stop') 'B: riwayat collector-hard-stop'
    Check ($took -ge $StopTimeoutSeconds) ("B: menunggu batas waktu {0} dtk sebelum paksa ({1:N1} dtk)" -f $StopTimeoutSeconds, $took)
    Check (-not (Test-Path (Join-Path $paths.State 'HALT'))) 'B: tanpa -Latch tidak memasang HALT'
} finally {
    Unregister-ScheduledTask -TaskPath '\QuantLab\' -TaskName 'Collector' -Confirm:$false -ErrorAction SilentlyContinue
    foreach ($p in $started) { if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue } }
}
Write-Host ""
Write-Host (Get-Content (Join-Path $paths.State 'deploy-history.jsonl') -Raw)
if ($fail) { Write-Host "$fail pemeriksaan GAGAL"; exit 1 }
Write-Host 'Semua pemeriksaan emergency stop lulus (hosted, bukan VPS-native)'
