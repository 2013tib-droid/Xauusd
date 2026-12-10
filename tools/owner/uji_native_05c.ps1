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
#>
param(
  [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f]{40}$')][string]$Sha,
  [string]$Branch = 'claude/eloquent-bohr-yimolz',
  [switch]$Hanya05C,
  [switch]$TanpaFetch   # dipakai CI hosted; owner tidak perlu
)
# 'Continue', bukan 'Stop': di PowerShell 5.1 stderr program native yang
# dialihkan (2>&1) berubah jadi error record dan akan menghentikan skrip.
# Setiap langkah native dicek lewat $LASTEXITCODE.
$ErrorActionPreference = 'Continue'
Set-StrictMode -Version Latest

function Info($m) { Write-Host "[W-NAT] $m" }

$repo = (git rev-parse --show-toplevel).Trim()
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$evidence = Join-Path $env:USERPROFILE "xauusd_evidence\wnat_$stamp"
$work = Join-Path $env:LOCALAPPDATA "QuantLab\wnat-$($Sha.Substring(0,12))"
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
if ($head -ne $Sha) { throw "Worktree $work ada di $head, bukan $Sha. Hapus foldernya lalu ulangi." }
if (git -C $work status --porcelain) { throw "Worktree $work tidak bersih. Hapus foldernya lalu ulangi." }

Set-Location $work
Info "venv baru + dependensi persis dari requirements (tanpa paket tambahan)"
if (-not (Test-Path .venv)) {
  py -3.12 -m venv .venv
  if ($LASTEXITCODE -ne 0) { python -m venv .venv }
}
$py = Join-Path $work '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { throw "venv gagal dibuat" }
& $py -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)"
if ($LASTEXITCODE -ne 0) { throw "Butuh Python 3.12 x64 (runbook 05C)" }
& $py -m pip install --disable-pip-version-check -q -r requirements-data.txt -r requirements-realtime.txt
if ($LASTEXITCODE -ne 0) { throw "pip install gagal" }
& $py -m pip check | Tee-Object (Join-Path $evidence 'pip-check.txt')
if ($LASTEXITCODE -ne 0) { throw "pip check gagal" }
& $py -m pip freeze | Out-File -Encoding utf8 (Join-Path $evidence 'pip-freeze.txt')

Info "Build dashboard (dibutuhkan tes API dashboard)"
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
$suites = @(@{ Nama = '05c'; Filter = 'phase_05c or collector_v2' })
if (-not $Hanya05C) { $suites += @{ Nama = 'lain'; Filter = 'not (phase_05c or collector_v2)' } }
$hasil = @()
foreach ($s in $suites) {
  Info "pytest suite $($s.Nama)"
  $xml = Join-Path $evidence "pytest-$($s.Nama).xml"
  $log = Join-Path $evidence "pytest-$($s.Nama).txt"
  & $py -m pytest tests/realtime -k $s.Filter -v -rfE -p no:cacheprovider --durations=25 `
      --junitxml=$xml 2>&1 | Tee-Object $log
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
