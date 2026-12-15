<#
.SYNOPSIS
  Pembungkus uji L8 native tanpa VS Code / Claude Code aktif. Dijalankan owner dari
  Windows PowerShell biasa. Tidak mengubah preflight, ambang, atau kontrak L8.

.DESCRIPTION
  Pembungkus ini hanya memanggil tools\owner\uji_l8_native.ps1 apa adanya dan menambah
  catatan yang tidak bergantung pada sesi agen:
    - stdout, stderr dan exit code proses paket L8 (berkas terpisah);
    - HEAD worktree, status bersih, SHA-256 skrip paket, preflight dan pembungkus ini;
    - stempel waktu mulai/selesai (lokal dan UTC), status W32Time sebelum dan sesudah;
    - daftar aplikasi pengganggu yang masih berjalan (VS Code, Claude, peramban, MT5);
    - folder bukti l8_* yang dibuat paket selama run ini;
    - SHA256SUMS atas semua berkas pembungkus.

  Pembungkus MENOLAK mulai (exit 3, tanpa menjalankan paket) bila:
    - VS Code (Code.exe) atau Claude Code (claude.exe) masih berjalan;
    - -ReviewRef atau -EdrL8Ref kosong (prasyarat review independen P1-01/02 dan
      keputusan owner EDR-L8-01 harus disebut, bukan diasumsikan);
    - HEAD worktree bukan -Sha atau worktree tidak bersih.
  Preflight resmi tetap dijalankan oleh paket L8 sendiri, dengan ambang yang sama
  (CPU <= 25 %, RAM >= 2 GiB, MT5 tertutup, jam, jaringan). Pembungkus tidak mengulang
  run yang gagal. -TungguTenang hanya jeda sebelum paket dimulai agar sisa beban dari
  menutup aplikasi reda; ini bukan perubahan metode preflight.

  -UjiKering menjalankan semua pemeriksaan dan pencatatan tanpa memanggil paket L8
  (untuk memastikan prosedur berjalan; hasilnya bukan bukti L8).

  Contoh (dari worktree kandidat terpatok, PowerShell biasa, bukan terminal VS Code):
    powershell -NoProfile -ExecutionPolicy Bypass -File tools\owner\l8_tanpa_agen.ps1 `
      -Sha <sha40> -Venv <path venv 3.12.10> -ReviewRef "<PR/laporan review>" -EdrL8Ref "<keputusan owner>"
#>
param(
  [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f]{40}$')][string]$Sha,
  [Parameter(Mandatory = $true)][string]$Venv,
  [string]$ReviewRef = '',
  [string]$EdrL8Ref = '',
  [int]$Ulang = 30,
  [int]$TungguTenang = 120,
  [switch]$UjiKering
)
$ErrorActionPreference = 'Continue'
Set-StrictMode -Version Latest

$repo = (git rev-parse --show-toplevel).Trim()
Set-Location $repo
$stamp = "$(Get-Date -Format 'yyyyMMdd-HHmmss')-$([Guid]::NewGuid().ToString('N').Substring(0,6))"
$out = Join-Path $env:USERPROFILE "xauusd_evidence\l8run_$stamp"
New-Item -ItemType Directory -Force $out | Out-Null
$meta = Join-Path $out 'pembungkus.txt'
function Note($m) { $line = "{0} | {1}" -f (Get-Date).ToUniversalTime().ToString('o'), $m; Write-Host $line; Add-Content -Encoding utf8 -Path $meta -Value $line }
function Hash($p) { if (Test-Path $p) { (Get-FileHash $p -Algorithm SHA256).Hash.ToLower() } else { 'TIDAK-ADA' } }
function Finish([int]$code) {
  Note "exit_pembungkus=$code"
  Get-ChildItem $out -File | Where-Object Name -ne 'SHA256SUMS.txt' | ForEach-Object {
    "$(Hash $_.FullName)  $($_.Name)" } | Out-File -Encoding ascii (Join-Path $out 'SHA256SUMS.txt')
  Write-Host "Bukti pembungkus: $out"
  exit $code
}

Note "mulai lokal=$((Get-Date).ToString('o')) uji_kering=$UjiKering"
Note "host=PowerShell $($PSVersionTable.PSVersion) pid=$PID"
$head = (git -C $repo rev-parse HEAD).Trim()
$dirty = @(git -C $repo status --porcelain)
Note "head=$head sha_diminta=$Sha bersih=$($dirty.Count -eq 0)"
foreach ($f in 'tools\owner\uji_l8_native.ps1', 'tools\owner\preflight_native.ps1', 'tools\owner\l8_tanpa_agen.ps1') {
  Note "sha256 $f=$(Hash (Join-Path $repo $f))"
}
Note "review_ref=[$ReviewRef] edr_l8_01_ref=[$EdrL8Ref]"
$apps = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -in 'Code', 'claude', 'chrome', 'msedge', 'terminal64' } |
  Group-Object ProcessName | ForEach-Object { "$($_.Name)=$($_.Count)" }
Note "aplikasi_berjalan=[$($apps -join ',')]"
Note "w32time_sebelum=$((sc.exe query w32time | Select-String STATE) -replace '\s+',' ')"
(w32tm /query /status 2>&1) | Out-File -Encoding utf8 (Join-Path $out 'w32tm_sebelum.txt')

$tolak = @()
if (Get-Process -Name 'Code', 'claude' -ErrorAction SilentlyContinue) { $tolak += 'VS Code / Claude Code masih berjalan' }
if (-not $ReviewRef) { $tolak += 'ReviewRef kosong (review independen P1-01/02 belum disebut)' }
if (-not $EdrL8Ref) { $tolak += 'EdrL8Ref kosong (keputusan owner EDR-L8-01 belum disebut)' }
if ($head -ne $Sha) { $tolak += "HEAD $head bukan SHA kandidat" }
if ($dirty.Count -ne 0) { $tolak += 'worktree tidak bersih' }
if ($tolak.Count -gt 0) {
  foreach ($t in $tolak) { Note "DITOLAK: $t" }
  if (-not $UjiKering) { Finish 3 }
  Note 'uji kering: penolakan dicatat, paket L8 tetap tidak dijalankan'
}

Note "jeda tenang $TungguTenang dtk sebelum paket"
Start-Sleep -Seconds ([Math]::Max(0, $TungguTenang))
if ($UjiKering) { Note 'UJI KERING: paket L8 tidak dipanggil'; Finish 0 }

# Cegah sleep hanya selama pembungkus hidup (bukan perubahan pengaturan daya permanen).
# Laptop owner: sleep AC 60 menit, hibernate 3 jam; run penuh bisa lebih lama tanpa input.
Add-Type -Namespace L8 -Name Daya -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
$prev = [L8.Daya]::SetThreadExecutionState([uint32]2147483649)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
Note "cegah_sleep_selama_run=$($prev -ne 0)"
$t0 = Get-Date
# Start-Process di PowerShell 5.1 tidak mengutip argumen; path berspasi dikutip manual.
$argv = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $repo 'tools\owner\uji_l8_native.ps1'),
          '-Sha', $Sha, '-Venv', $Venv, '-Ulang', "$Ulang") | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }
Note "perintah=powershell.exe $($argv -join ' ')"
$p = Start-Process -FilePath 'powershell.exe' -ArgumentList ($argv -join ' ') -NoNewWindow -Wait -PassThru `
       -RedirectStandardOutput (Join-Path $out 'stdout.txt') -RedirectStandardError (Join-Path $out 'stderr.txt')
$code = $p.ExitCode
[L8.Daya]::SetThreadExecutionState([uint32]2147483648) | Out-Null  # ES_CONTINUOUS: kembalikan normal
Note ("paket_l8_exit={0} durasi={1:N0}s selesai_lokal={2}" -f $code, ((Get-Date) - $t0).TotalSeconds, (Get-Date).ToString('o'))
$folders = @(Get-ChildItem (Join-Path $env:USERPROFILE 'xauusd_evidence') -Directory -Filter 'l8_*' |
  Where-Object { $_.CreationTime -ge $t0.AddSeconds(-5) } | ForEach-Object Name)
Note "folder_bukti_paket=[$($folders -join ',')]"
Note "w32time_sesudah=$((sc.exe query w32time | Select-String STATE) -replace '\s+',' ')"
(w32tm /query /status 2>&1) | Out-File -Encoding utf8 (Join-Path $out 'w32tm_sesudah.txt')
Note 'L8 PASS hanya lewat review independen atas bukti + keputusan owner. Pembungkus tidak menilai.'
Finish $code
