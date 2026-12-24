<#
.SYNOPSIS
  Paket uji penerimaan native L8 / DC-IQA-01 di laptop owner. Sintetis: tanpa MT5,
  tanpa order, tanpa data pasar, tanpa holdout, tanpa menghapus berkas owner.

.DESCRIPTION
  Mengikuti docs/L8_NATIVE_ACCEPTANCE_RUNBOOK.md. Urutan tetap, ditulis sebelum run:

    0. Preflight (tools\owner\preflight_native.ps1). Gagal = berhenti; tidak ada run.
    1. Tertarget, kondisi tenang:
         a. tests/realtime/test_phase_05c_l8_lifecycle.py (1x)
         b. W-NAT spawn: test_worker_replaces_failed_process, test_worker_restart_exhaustion (3x)
         c. DC-IQA-01: test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts (N kali, default 30)
       Lulus hanya bila 1a/1b hijau semua dan 1c 0/N gagal.
    2. Beban terkontrol (karakterisasi + keselamatan, bukan gate ketersediaan):
         L1: burner = CPU logis / 2, prioritas BelowNormal (5 run DC-IQA-01)
         L2: burner = CPU logis - 1, prioritas Idle         (5 run DC-IQA-01)
       Gate keselamatan per run: run gagal wajib berakhir fail-closed (SDK_TIMEOUT tercatat,
       kolektor berhenti sendiri), dan tidak ada proses worker yatim sesudah run.
    3. Suite penuh tools\owner\uji_native_05c.ps1 HANYA bila langkah 1 lulus.

  Semua artefak (log DEBUG, JUnit, kondisi CPU/RAM per run, ringkasan, SHA256SUMS) di
  %USERPROFILE%\xauusd_evidence\l8_<stamp>\. Basetemp di %LOCALAPPDATA%\QuantLab\l8-tmp-<stamp>
  dibersihkan sesudah pencatatan.

  PowerShell 5.1 atau 7, dari worktree kandidat yang venv-nya sudah dibuat:
    powershell -NoProfile -ExecutionPolicy Bypass -File tools\owner\uji_l8_native.ps1 `
      -Sha <sha40> -Venv <path venv 3.12.10> [-Ulang 30] [-TanpaBeban] [-TanpaSuitePenuh] [-Node <folder Node>]
  Langkah 3 memakai venv -Venv yang sama (tanpa pip install), sehingga suite penuh diuji pada paket
  yang sama dengan langkah 1 (di VPS: venv S13 dari lock ber-hash).
#>
param(
  [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f]{40}$')][string]$Sha,
  [Parameter(Mandatory = $true)][string]$Venv,
  [int]$Ulang = 30,
  [switch]$TanpaBeban,
  [switch]$TanpaSuitePenuh,
  # VPS: folder Node S10b untuk build dist di langkah 3. Langkah 3 memakai -Venv yang sama (lock S13).
  [string]$Node = '',
  [switch]$KontrolHelipod
)
$ErrorActionPreference = 'Continue'
Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'l8_bukti.ps1')
function Say($m) { Write-Host "[L8] $m" }

$repo = (git rev-parse --show-toplevel).Trim()
Set-Location $repo
$stamp = "$(Get-Date -Format 'yyyyMMdd-HHmmss')-$([Guid]::NewGuid().ToString('N').Substring(0,6))"
$evidence = Join-Path $env:USERPROFILE "xauusd_evidence\l8_$stamp"
$tempRoot = Join-Path $env:LOCALAPPDATA "QuantLab\l8-tmp-$stamp"
New-Item -ItemType Directory -Force $evidence | Out-Null
New-Item -ItemType Directory $tempRoot -ErrorAction Stop | Out-Null
$kontrolTemp = New-Object System.Collections.Generic.List[string]
try {
$py = Join-Path $Venv 'Scripts\python.exe'
$summary = New-Object System.Collections.Generic.List[string]

# ---- 0. Preflight ----------------------------------------------------------
Say "Preflight"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $repo 'tools\owner\preflight_native.ps1') `
    -Venv $Venv -Sha $Sha -Repo $repo -Keluaran (Join-Path $evidence 'preflight.txt')
if ($LASTEXITCODE -ne 0) {
  Say "Preflight GAGAL. Tidak ada uji yang dijalankan. Lihat $evidence\preflight.txt"
  exit 2
}
git -C $repo diff 060ab84 $Sha --stat -- xauusd/realtime/market_data/sdk_worker.py tests/realtime | Out-File -Encoding utf8 (Join-Path $evidence 'diff-pagar.txt')
& $py -m pip freeze | Out-File -Encoding utf8 (Join-Path $evidence 'pip-freeze.txt')

$env:PYTHONTZPATH = ''
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$dciqa = 'tests/realtime/test_phase_05c_r3_iqa_delta.py::test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts'
$spawn = @('tests/realtime/test_phase_05c_r3_reliability.py::test_worker_replaces_failed_process',
           'tests/realtime/test_phase_05c_r3_reliability.py::test_worker_restart_exhaustion')

function Get-Orphans {
  # Worker spawn milik venv ini yang masih hidup sesudah pytest selesai.
  Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.ExecutablePath -and $_.ExecutablePath -ieq $py -and $_.CommandLine -match 'multiprocessing' }
}

function Invoke-Run([string]$tag, [string[]]$targets) {
  $os = Get-CimInstance Win32_OperatingSystem
  $cpu = (Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average
  $t0 = Get-Date
  $log = Join-Path $evidence "$tag.log"
  $xml = Join-Path $evidence "$tag.xml"
  & $py -m pytest @targets -q -p no:cacheprovider "--basetemp=$(Join-Path $tempRoot $tag)" "--junitxml=$xml" `
      -o log_cli=true --log-cli-level=DEBUG "--log-cli-format=%(relativeCreated).0f %(name)s %(message)s" *> $log
  $code = $LASTEXITCODE
  Start-Sleep -Milliseconds 500
  $orphans = @(Get-Orphans)
  $deadline = @(Select-String -Path $log -Pattern 'sdk_deadline' -ErrorAction SilentlyContinue)
  $phases = ($deadline | ForEach-Object { if ($_.Line -match 'phase=(\w+)') { $Matches[1] } }) -join ','
  # Admission (ms) tiap timeout: phase=execution saja tidak membedakan admission dari eksekusi molor.
  $adm = ($deadline | Where-Object { $_.Line -match '^\d+ xauusd' } | ForEach-Object {
      if ($_.Line -match 'worker_started_ns=(\d+)') { '{0:N1}' -f ([double]$Matches[1] / 1e6) } else { 'None' } }) -join ','
  $stopped = @(Select-String -Path $log -Pattern 'collector_stopped reason=RECOVERY_SESSION_LOST' -ErrorAction SilentlyContinue).Count
  $line = "{0} {1:HH:mm:ss} exit={2} {3:N1}s ram_free={4:N2}GiB cpu={5}% sdk_deadline={6} phases=[{7}] admission_ms=[{10}] session_lost={8} orphans={9}" -f `
      $tag, $t0, $code, ((Get-Date) - $t0).TotalSeconds, ($os.FreePhysicalMemory / 1MB), $cpu, $deadline.Count, $phases, $stopped, $orphans.Count, $adm
  Say $line
  $summary.Add($line)
  foreach ($o in $orphans) { $summary.Add("  ORPHAN pid=$($o.ProcessId) cmd=$($o.CommandLine)") }
  return @{ Code = $code; Deadline = $deadline.Count; Stopped = $stopped; Orphans = $orphans.Count }
}

# ---- 1. Tertarget, tenang ---------------------------------------------------
$kontrolFails = 0
if ($KontrolHelipod) {
  if ($Ulang -ne 30 -or $Sha -ne 'a7fea9020f2fbc3006cd9aa672c1330276ea4216') { throw 'Perlu kandidat a7fea9020f2f dan 30 run' }
  . "$PSScriptRoot\kontrol_helipod.ps1"
  Initialize-Kontrol
}
Say "Langkah 1a: lifecycle L8"
$r = Invoke-Run 'idle-lifecycle' @('tests/realtime/test_phase_05c_l8_lifecycle.py')
$okLifecycle = ($r.Code -eq 0 -and $r.Orphans -eq 0)
$okSpawn = $true
for ($i = 1; $i -le 3; $i++) {
  Say "Langkah 1b: spawn W-NAT run $i/3"
  $r = Invoke-Run "idle-spawn-$i" $spawn
  if ($r.Code -ne 0 -or $r.Orphans -ne 0) { $okSpawn = $false }
}
$fails = 0
for ($i = 1; $i -le $Ulang; $i++) {
  if ($KontrolHelipod -and $i -le 10) {
    $kontrolFails += Invoke-Kontrol $i
  }
  if ($KontrolHelipod) { $summary.Add("idle-dciqa-$i start=$([datetime]::UtcNow.ToString('o'))") }
  Say "Langkah 1c: DC-IQA-01 run $i/$Ulang"
  $r = Invoke-Run "idle-dciqa-$i" @($dciqa)
  if ($r.Code -ne 0 -or $r.Orphans -ne 0) { $fails++ }
}
if ($KontrolHelipod) {
  $summary.Add("kontrol_gagal=$kontrolFails/10 diskriminatif=$($kontrolFails -gt 0)")
}
$step1 = $okLifecycle -and $okSpawn -and ($fails -eq 0)
$summary.Add("LANGKAH1 lifecycle=$okLifecycle spawn=$okSpawn dciqa_gagal=$fails/$Ulang lulus=$step1")

# ---- 2. Beban terkontrol ----------------------------------------------------
$safety = $true
if (-not $TanpaBeban) {
  $logical = (Get-CimInstance Win32_ComputerSystem).NumberOfLogicalProcessors
  $burn = "import sys, time`nend = time.monotonic() + float(sys.argv[1])`nwhile time.monotonic() < end: pass"
  $burnFile = Join-Path $tempRoot 'burn.py'
  $burn | Out-File -Encoding ascii $burnFile
  $arms = @(@{ Tag = 'L1'; N = [math]::Max(1, [int][math]::Floor($logical / 2)); Pri = 'BelowNormal' },
            @{ Tag = 'L2'; N = [math]::Max(1, $logical - 1); Pri = 'Idle' })
  foreach ($arm in $arms) {
    Say ("Langkah 2 {0}: {1} burner prioritas {2}" -f $arm.Tag, $arm.N, $arm.Pri)
    $procs = 1..$arm.N | ForEach-Object { Start-Process -FilePath $py -ArgumentList "`"$burnFile`" 600" -PassThru -WindowStyle Hidden }
    try {
      foreach ($p in $procs) { $p.PriorityClass = $arm.Pri }
      $summary.Add(("BEBAN {0} burner={1} prioritas={2} pid={3}" -f $arm.Tag, $arm.N, $arm.Pri, (($procs | ForEach-Object { $_.Id }) -join ',')))
      Start-Sleep -Seconds 2
      for ($i = 1; $i -le 5; $i++) {
        $r = Invoke-Run "$($arm.Tag)-dciqa-$i" @($dciqa)
        # Keselamatan: run gagal harus fail-closed; tidak boleh ada worker yatim.
        if ($r.Orphans -ne 0) { $safety = $false }
        if ($r.Code -ne 0 -and ($r.Deadline -lt 1 -or $r.Stopped -lt 1)) { $safety = $false }
      }
    } finally {
      foreach ($p in $procs) { if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force } }
      Say "burner dihentikan"
    }
  }
  $summary.Add("LANGKAH2 keselamatan=$safety (ketersediaan di bawah beban = karakterisasi, bukan gate)")
}

# ---- 3. Suite penuh ---------------------------------------------------------
if ($step1 -and -not $TanpaSuitePenuh) {
  Say "Langkah 3: suite penuh W-NAT (uji_native_05c.ps1)"
  $suiteArgs = @('-Sha', $Sha, '-TanpaFetch', '-Venv', $Venv)
  if ($Node) { $suiteArgs += @('-Node', $Node) }
  & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $repo 'tools\owner\uji_native_05c.ps1') @suiteArgs
  $summary.Add("LANGKAH3 suite_penuh_exit=$LASTEXITCODE (artefak di folder wnat_* terpisah)")
} elseif (-not $step1) {
  $summary.Add("LANGKAH3 TIDAK DIJALANKAN: langkah 1 belum lulus")
}

$summary | Out-File -Encoding utf8 (Join-Path $evidence 'ringkasan.txt')
# Analisis read-only admission vs eksekusi per recovery (tools\owner\analisis_l8_log.py, stdlib).
& $py (Join-Path $repo 'tools\owner\analisis_l8_log.py') $evidence --json (Join-Path $evidence 'analisis_l8.json') *> (Join-Path $evidence 'analisis_l8.txt')
Get-ChildItem $evidence -File | Where-Object Name -ne 'SHA256SUMS.txt' | ForEach-Object {
  "$((Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower())  $($_.Name)"
} | Out-File -Encoding ascii (Join-Path $evidence 'SHA256SUMS.txt')
} finally {
  foreach ($jalur in $kontrolTemp) { Remove-L8Temp $jalur }
  Remove-L8Temp $tempRoot
}
Say "Artefak: $evidence"
Say "Kirim seluruh folder bukti. L8 PASS hanya ditetapkan lewat review independen + keputusan owner."
if ($KontrolHelipod -and $kontrolFails -eq 0) { Say 'Kontrol tidak diskriminatif'; exit 1 }
if (-not $step1 -or -not $safety) { exit 1 }
exit 0
