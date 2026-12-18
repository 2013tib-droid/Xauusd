<#
.SYNOPSIS
  Uji ulang native Windows Phase 05C (W-NAT) — satu perintah, tanpa MT5, tanpa order.

.DESCRIPTION
  Menjalankan tests/realtime di laptop owner pada commit yang dipatok, di worktree
  terpisah dan venv baru, lalu menyimpan artefak lengkap (JUnit XML, log teks,
  pip freeze, info environment, SHA-256) di %USERPROFILE%\xauusd_evidence\.

  Yang TIDAK dilakukan skrip ini: menyentuh checkout/stash kamu, membuka MT5,
  mengunduh data pasar, menjalankan backtest, atau membuka holdout.

  Perintah (PowerShell 5.1 atau 7, dari folder repo):
    powershell -ExecutionPolicy Bypass -File tools\owner\uji_native_05c.ps1 -Sha <SHA dari PR>

  Lama: 05C ±10–20 menit; suite 05A/dashboard bisa ±1 jam di Windows karena setiap
  commit SQLite (synchronous=FULL) memanggil FlushFileBuffers. Itu wajar.

  -RegresiPenuh: regresi Windows seluruh tests/ + tools/owner/tests + deployment/vps/tests (±1 jam) di venv
  yang sama, sesudah build dashboard, dengan keempat requirements. Tanpa
  --continue-on-collection-errors: error koleksi menggagalkan run. Modul POSIX-only
  W-NAT-07 dikecualikan oleh tests/conftest.py dan dicantumkan di ringkasan pytest.
  -TanpaRealtime (hanya CI, bersama -RegresiPenuh): tests/realtime dilewati karena job
  W-NAT 05c/lain menjalankannya di Windows pada SHA yang sama; runner hosted terlalu
  lambat untuk keduanya dalam satu job. Owner menjalankan -RegresiPenuh tanpa switch ini.

  -Venv <folder>: pakai venv yang sudah ada (di VPS: venv S13 dari lock ber-hash) alih-alih membuat
  venv baru dari requirements. Tidak ada pip install; versi 3.12.10 AMD64 dan pip check tetap wajib.
  Tanpa ini, di VPS yang dibangun Deploy-QuantLabVps.ps1 skrip berhenti karena python/py tidak ada di
  PATH (Python NuGet terpasang di C:\QuantLab\python\3.12.10), dan venv dari requirements bukan lock
  yang diterima (MIG-E-01).
  -Node <folder>: folder berisi node.exe/npm.cmd (di VPS: Node.InstallDir dari langkah S10b). Tanpa
  npm, build dist gagal dan skrip berhenti (bukan melewati tes dashboard).
#>
param(
  [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f]{40}$')][string]$Sha,
  [string]$Branch = 'main',
  [switch]$Hanya05C,
  [switch]$RegresiPenuh,
  [switch]$TanpaRealtime,   # hanya CI; lihat keterangan di atas
  [switch]$TanpaFetch,  # dipakai CI hosted; owner tidak perlu
  [string]$Venv = '',
  [string]$Node = ''
)
# 'Continue', bukan 'Stop': di PowerShell 5.1 stderr program native yang
# dialihkan (2>&1) berubah jadi error record dan akan menghentikan skrip.
# Setiap langkah native dicek lewat $LASTEXITCODE.
$ErrorActionPreference = 'Continue'
Set-StrictMode -Version Latest

function Info($m) { Write-Host "[W-NAT] $m" }
if ($Hanya05C -and $RegresiPenuh) { throw "-Hanya05C dan -RegresiPenuh tidak boleh dipakai bersamaan" }
if ($TanpaRealtime -and -not $RegresiPenuh) { throw "-TanpaRealtime hanya berlaku bersama -RegresiPenuh" }

$repo = (git rev-parse --show-toplevel).Trim()
$stamp = "$(Get-Date -Format 'yyyyMMdd-HHmmss')-$([Guid]::NewGuid().ToString('N').Substring(0,8))"
$evidence = Join-Path $env:USERPROFILE "xauusd_evidence\wnat_$stamp"
$work = Join-Path $env:LOCALAPPDATA "QuantLab\wnat-$($Sha.Substring(0,12))"
$tempRoot = Join-Path $env:LOCALAPPDATA "QuantLab\wnat-tmp-$stamp"
New-Item -ItemType Directory -Force $evidence | Out-Null

Info "Ambil $Branch dan patok ke $Sha"
if (-not $TanpaFetch) {
  git -C $repo fetch origin $Branch
  if ($LASTEXITCODE -ne 0) { throw "git fetch gagal" }
}
git -C $repo cat-file -e "$Sha^{commit}"
if ($LASTEXITCODE -ne 0) { throw "SHA $Sha tidak ada setelah fetch" }
if (-not (Test-Path $work)) {
  git -C $repo worktree add --detach $work $Sha
  if ($LASTEXITCODE -ne 0) { throw "git worktree add gagal" }
}
$head = (git -C $work rev-parse HEAD).Trim()
if ($head -ne $Sha) { throw "Worktree $work ada di $head, berbeda dengan $Sha. Simpan folder itu untuk diperiksa." }
if (git -C $work status --porcelain) { throw "Worktree $work tidak bersih. Simpan folder itu untuk diperiksa." }

Set-Location $work
if ($Venv) {
  if ($RegresiPenuh) { Info "PERINGATAN: -RegresiPenuh dengan -Venv memakai paket venv itu apa adanya (tanpa pip install)" }
  $py = Join-Path $Venv 'Scripts\python.exe'
  if (-not (Test-Path $py)) { throw "venv tidak ditemukan: $py" }
  Info "venv yang sudah ada (tanpa pip install): $Venv"
} else {
Info "venv khusus worktree + dependensi persis dari requirements"
if (-not (Test-Path .venv)) {
  $versionCode = "import sys; print('.'.join(map(str, sys.version_info[:3])))"
  if ((Get-Command python -ErrorAction SilentlyContinue) -and
      (python -c $versionCode) -eq '3.12.10') {
    python -m venv .venv
  } else {
    py -3.12 -m venv .venv
  }
  if ($LASTEXITCODE -ne 0) { throw "venv gagal dibuat" }
}
$py = Join-Path $work '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { throw "venv gagal dibuat" }
$requirements = @('-r', 'requirements-data.txt', '-r', 'requirements-realtime.txt')
if ($RegresiPenuh) {
  $requirements += @('-r', 'requirements-drive-oauth.txt', '-r', 'requirements-low-storage-backup.txt')
}
& $py -m pip install --disable-pip-version-check -q @requirements
if ($LASTEXITCODE -ne 0) { throw "pip install gagal" }
}
& $py -c "import platform, sys; sys.exit(0 if sys.version_info[:3] == (3, 12, 10) and platform.machine() == 'AMD64' else 1)"
if ($LASTEXITCODE -ne 0) { throw "Butuh Python 3.12.10 x64 untuk bukti B20. Periksa interpreter $py." }
& $py -m pip check | Tee-Object (Join-Path $evidence 'pip-check.txt')
if ($LASTEXITCODE -ne 0) { throw "pip check gagal" }
& $py -m pip freeze | Out-File -Encoding utf8 (Join-Path $evidence 'pip-freeze.txt')

Info "Build dashboard (dibutuhkan tes API dashboard)"
if ($Node) {
  if (-not (Test-Path (Join-Path $Node 'npm.cmd'))) { throw "npm.cmd tidak ada di $Node" }
  $env:Path = "$Node;$env:Path"
}
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) { throw "npm.cmd tidak ditemukan; berikan -Node <folder Node> (VPS: S10b)" }
npm.cmd ci --prefix web/quantlab --no-audit --no-fund
if ($LASTEXITCODE -ne 0) { throw "npm ci gagal" }
npm.cmd run build --prefix web/quantlab
if ($LASTEXITCODE -ne 0) { throw "npm build gagal" }

@(
  "sha=$head", "branch=$Branch", "waktu_lokal=$(Get-Date -Format o)",
  "os=$((Get-CimInstance Win32_OperatingSystem).Caption) $([Environment]::OSVersion.Version)",
  "python=$(& $py -c "import sys, platform; print(sys.version.split()[0], platform.machine())")",
  "clock=$(& $py -c "import time; print({n: time.get_clock_info(n).resolution for n in ('monotonic', 'perf_counter', 'time')})")",
  "node=$(node --version)", "powershell=$($PSVersionTable.PSVersion)"
) | Out-File -Encoding utf8 (Join-Path $evidence 'environment.txt')

$env:PYTHONTZPATH = ''
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
if ($RegresiPenuh) {
  $regresiArgs = @('tests', 'tools/owner/tests', 'deployment/vps/tests')
  if ($TanpaRealtime) { $regresiArgs += '--ignore=tests/realtime' }
  $suites = @(@{ Nama = 'regresi'; Args = $regresiArgs })
} else {
  $suites = @(@{ Nama = '05c'; Args = @('tests/realtime', '-k', 'phase_05c or collector_v2') })
  if (-not $Hanya05C) { $suites += @{ Nama = 'lain'; Args = @('tests/realtime', '-k', 'not (phase_05c or collector_v2)') } }
}
$hasil = @()
New-Item -ItemType Directory -Path $tempRoot -ErrorAction Stop | Out-Null
foreach ($s in $suites) {
  Info "pytest suite $($s.Nama)"
  $xml = Join-Path $evidence "pytest-$($s.Nama).xml"
  $log = Join-Path $evidence "pytest-$($s.Nama).txt"
  # Temp di luar Git untuk journal sintetis, tanpa junction pytest-current.
  $baseTemp = Join-Path $tempRoot $s.Nama
  $pytestArgs = $s.Args
  & $py -m pytest @pytestArgs -v -rfE -p no:cacheprovider --durations=25 `
      "--basetemp=$baseTemp" "--junitxml=$xml" 2>&1 | Tee-Object $log
  $hasil += "suite=$($s.Nama) exit=$LASTEXITCODE"
}
$hasil | Out-File -Encoding utf8 (Join-Path $evidence 'ringkasan.txt')
Get-ChildItem $evidence -File | Where-Object Name -ne 'SHA256SUMS.txt' | ForEach-Object {
  "$((Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower())  $($_.Name)"
} | Out-File -Encoding ascii (Join-Path $evidence 'SHA256SUMS.txt')

Info ($hasil -join '; ')
Info "Artefak: $evidence"
Info "Kirim seluruh folder itu (bukan screenshot). Tidak berisi kredensial atau data pasar."
if ($hasil -match 'exit=[^0]') { exit 1 }
exit 0
