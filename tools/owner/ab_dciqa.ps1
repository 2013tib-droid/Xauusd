<#
.SYNOPSIS
  A/B diagnostik DC-IQA-01: basis vs kandidat, berselang-seling, SATU venv yang sama untuk kedua
  lengan (kesetaraan dependency terjamin, bukan sekadar pip freeze yang dibandingkan). Bukan uji
  penerimaan L8 dan bukan pengganti paket uji_l8_native.ps1.

.DESCRIPTION
  Rancangan ditetapkan sebelum run (tanpa ulangan bila ada yang gagal):
    - N pasangan (default 10), urutan basis lalu kandidat pada pasangan ganjil, kandidat lalu basis
      pada pasangan genap (menetralkan efek urutan).
    - Tes: test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts, log DEBUG dengan
      format paket L8 sehingga tools\owner\analisis_l8_log.py bisa memecah admission/eksekusi.
    - Sebelum mulai: tolak (exit 3) bila ada proses terlarang L8-WRAP-01 (tools\owner\l8_proses.ps1)
      atau worktree tidak bersih / HEAD bukan SHA yang diminta. Selama run: catat proses terlarang
      yang muncul (run diberi tanda terkontaminasi, exit 4), tanpa membunuh proses.
    - Sesudah tiap run: hitung worker yatim (python.exe venv ini dengan 'multiprocessing').
  Keluaran: %USERPROFILE%\xauusd_evidence\ab_<stamp>\ (log, JUnit, ringkasan.txt, analisis per
  lengan, SHA256SUMS). Basetemp di %LOCALAPPDATA%\QuantLab\ab-tmp-<stamp>, dibersihkan sesudah pencatatan.

  powershell -NoProfile -ExecutionPolicy Bypass -File tools\owner\ab_dciqa.ps1 `
    -BasisWorktree <path> -BasisSha <sha40> -KandidatWorktree <path> -KandidatSha <sha40> -Venv <venv 3.12.10>
#>
param(
  [Parameter(Mandatory = $true)][string]$BasisWorktree,
  [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f]{40}$')][string]$BasisSha,
  [Parameter(Mandatory = $true)][string]$KandidatWorktree,
  [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f]{40}$')][string]$KandidatSha,
  [Parameter(Mandatory = $true)][string]$Venv,
  [int]$Pasangan = 10
)
$ErrorActionPreference = 'Continue'
Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'l8_bukti.ps1')
. (Join-Path $PSScriptRoot 'l8_proses.ps1')
$stamp = "$(Get-Date -Format 'yyyyMMdd-HHmmss')-$([Guid]::NewGuid().ToString('N').Substring(0,6))"
$out = Join-Path $env:USERPROFILE "xauusd_evidence\ab_$stamp"
$tmp = Join-Path $env:LOCALAPPDATA "QuantLab\ab-tmp-$stamp"
New-Item -ItemType Directory $out, $tmp -ErrorAction Stop | Out-Null
$py = Join-Path $Venv 'Scripts\python.exe'
$test = 'tests/realtime/test_phase_05c_r3_iqa_delta.py::test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts'
function Note($m) { $l = "{0} | {1}" -f (Get-Date).ToUniversalTime().ToString('o'), $m; Write-Host $l; Add-Content -Encoding utf8 (Join-Path $out 'ringkasan.txt') $l }
function Finish([int]$code) {
  Note "exit=$code"
  Get-ChildItem $out -File -Recurse | Where-Object Name -ne 'SHA256SUMS.txt' | ForEach-Object {
    "$((Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower())  $($_.FullName.Substring($out.Length + 1))" } |
    Out-File -Encoding ascii (Join-Path $out 'SHA256SUMS.txt')
  Remove-L8Temp $tmp
  Write-Host "Bukti A/B: $out"
  exit $code
}

$arms = [ordered]@{ basis = @{ Wt = $BasisWorktree; Sha = $BasisSha }; kandidat = @{ Wt = $KandidatWorktree; Sha = $KandidatSha } }
$tolak = @()
foreach ($k in $arms.Keys) {
  $a = $arms[$k]
  $head = (git -C $a.Wt rev-parse HEAD 2>$null)
  $dirty = @(git -C $a.Wt status --porcelain 2>$null)
  Note "lengan=$k worktree=$($a.Wt) head=$head sha=$($a.Sha) bersih=$($dirty.Count -eq 0)"
  if ($head -ne $a.Sha) { $tolak += "$k HEAD $head bukan $($a.Sha)" }
  if ($dirty.Count) { $tolak += "$k worktree tidak bersih" }
}
Note "python=$(& $py -c 'import sys; print(sys.version.split()[0])') venv_sama_untuk_kedua_lengan=$Venv"
& $py -m pip freeze | Out-File -Encoding utf8 (Join-Path $out 'pip-freeze.txt')
foreach ($baris in @(Format-L8Temuan -Temuan (Get-L8ProsesTerlarang -Proses @(Get-Process)))) { $tolak += "proses terlarang $baris" }
if ($tolak.Count) { foreach ($t in $tolak) { Note "DITOLAK: $t" }; Finish 3 }

$env:PYTHONTZPATH = ''; $env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'; $env:PYTHONDONTWRITEBYTECODE = '1'
$hasil = @{ basis = 0; kandidat = 0 }
$kontaminasi = $false
foreach ($i in 1..$Pasangan) {
  $urutan = if ($i % 2) { @('basis', 'kandidat') } else { @('kandidat', 'basis') }
  foreach ($k in $urutan) {
    $tag = "$k-dciqa-$i"
    New-Item -ItemType Directory -Force (Join-Path $out $k) | Out-Null
    $log = Join-Path $out "$k\$tag.log"
    $cpu = Invoke-L8Pantau "$tag/cpu" {
      (Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average
    }
    $t0 = Get-Date
    Push-Location $arms[$k].Wt
    & $py -m pytest $test -q -p no:cacheprovider "--basetemp=$(Join-Path $tmp $tag)" "--junitxml=$(Join-Path $out "$k\$tag.xml")" `
        -o log_cli=true --log-cli-level=DEBUG "--log-cli-format=%(relativeCreated).0f %(name)s %(message)s" *> $log
    $code = $LASTEXITCODE
    Pop-Location
    Start-Sleep -Milliseconds 500
    $yatim = Invoke-L8Pantau "$tag/yatim" {
      @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -match 'multiprocessing' }).Count
    }
    $lain = Invoke-L8Pantau "$tag/larangan" {
      Get-L8ProsesTerlarang -Proses @(Get-Process) -AbaikanKategori 'python'
    }
    if ($null -eq $lain) { $lain = @() }
    if ($lain.Count) { $kontaminasi = $true }
    if ($code -ne 0) { $hasil[$k]++ }
    Note ("{0} exit={1} {2:N1}s cpu={3}% yatim={4} terlarang=[{5}]" -f $tag, $code, ((Get-Date) - $t0).TotalSeconds, $cpu, $yatim,
          (($lain | ForEach-Object { $_.Nama }) -join ','))
  }
}
Note "RINGKAS basis_gagal=$($hasil.basis)/$Pasangan kandidat_gagal=$($hasil.kandidat)/$Pasangan terkontaminasi=$kontaminasi"
foreach ($k in $arms.Keys) {
  & $py (Join-Path $arms.kandidat.Wt 'tools\owner\analisis_l8_log.py') (Join-Path $out $k) `
      --json (Join-Path $out "analisis_$k.json") *> (Join-Path $out "analisis_$k.txt")
}
Note 'Diagnostik saja. Bukan penerimaan L8; penilaian lewat review independen + keputusan owner.'
if ($kontaminasi) { Finish 4 }
Finish 0
