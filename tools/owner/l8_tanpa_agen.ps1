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
    - boot terakhir (Event 12) dan offset NTP terukur tepat sebelum paket dimulai (hanya dicatat,
      dinilai nilai_bukti_l8.py pada jalur V1b-MB);
    - folder bukti l8_* yang dibuat paket selama run ini;
    - SHA256SUMS atas semua berkas pembungkus.

  Pembungkus MENOLAK mulai (exit 3, tanpa menjalankan paket) bila:
    - ada proses latar yang dilarang runbook bagian 0 (L8-WRAP-01, daftar di tools\owner\l8_proses.ps1):
      agen (VS Code, Claude), peramban (chrome, msedge, firefox, brave, opera, vivaldi;
      msedgewebview2 dikecualikan dan dicatat), Python lain, MT5. Diperiksa DUA kali: saat mulai
      dan lagi tepat sesudah jeda tenang, karena Edge "Startup boost" / Chrome latar bisa hidup
      kembali sendiri. Pembungkus tidak pernah menutup proses; owner yang menutup;
    - -ReviewRef atau -EdrL8Ref kosong (prasyarat review independen P1-01/02 dan
      keputusan owner EDR-L8-01 harus disebut, bukan diasumsikan);
    - HEAD worktree bukan -Sha atau worktree tidak bersih.
  Selama paket berjalan, proses dipantau tiap 5 dtk. Bila proses terlarang muncul di tengah run,
  run diberi tanda TERKONTAMINASI dan pembungkus keluar dengan exit 4 (paket tetap dibiarkan selesai,
  exit paket dicatat terpisah). Run terkontaminasi bukan bukti L8 dan tidak boleh diulang otomatis.

  Preflight resmi tetap dijalankan oleh paket L8 sendiri, dengan ambang yang sama
  (CPU <= 25 %, RAM >= 2 GiB, MT5 tertutup, jam, jaringan). Pembungkus tidak mengulang
  run yang gagal. -TungguTenang hanya jeda sebelum paket dimulai agar sisa beban dari
  menutup aplikasi reda; ini bukan perubahan metode preflight.

  -UjiKering menjalankan semua pemeriksaan dan pencatatan tanpa memanggil paket L8
  (untuk memastikan prosedur berjalan; hasilnya bukan bukti L8).

  -DelaySeconds N (default 0, maks 2147483) menambah jeda awal SEBELUM jeda tenang, supaya owner bisa
  memutus RDP sesudah perintah dijalankan. Baris `mulai_jeda` dan `mulai_pengukuran` di pembungkus.txt
  mencatat waktu UTC keduanya. Jeda ini tidak diteruskan ke paket dan tidak mengubah preflight,
  deadline 150 ms maupun gate idle 0/30.

  -KontrolHelipod diteruskan ke paket: 10 run DC-IQA-01 pada basis 060ab84 (tools\owner\kontrol_helipod.ps1)
  berselang-seling dengan 10 run kandidat pertama. Hanya untuk K2 Helipod lewat
  reports\fase6_20261219\run_ab_helipod.ps1; urutan lengkap di runbook L8 bagian 5.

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
  [switch]$UjiKering,
  # VPS: folder Node S10b, diteruskan ke uji_l8_native.ps1 untuk build dist di langkah 3.
  [string]$Node = '',
  [switch]$KontrolHelipod,
  [ValidateRange(0,2147483)][int]$DelaySeconds = 0
)
$ErrorActionPreference = 'Continue'
Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'l8_bukti.ps1')

$repo = (git rev-parse --show-toplevel).Trim()
Set-Location $repo
. (Join-Path $repo 'tools\owner\l8_proses.ps1')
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
$package = Join-Path $PSScriptRoot 'uji_l8_native.ps1'
Note "wrapper=$PSCommandPath sha256=$(Hash $PSCommandPath)"
Note "package=$package sha256=$(Hash $package)"
if ($KontrolHelipod) {
  Note "kontrol_sha256=$(Hash (Join-Path $PSScriptRoot 'kontrol_helipod.ps1'))"
}
foreach ($f in 'tools\owner\uji_l8_native.ps1', 'tools\owner\preflight_native.ps1', 'tools\owner\l8_tanpa_agen.ps1', 'tools\owner\l8_proses.ps1', 'tools\owner\l8_bukti.ps1') {
  Note "worktree sha256 $f=$(Hash (Join-Path $repo $f))"
}
Note "review_ref=[$ReviewRef] edr_l8_01_ref=[$EdrL8Ref]"
function Periksa-Larangan([string]$tahap, [string[]]$abaikan = @()) {
  # L8-WRAP-01: klasifikasi saja; tidak ada proses yang ditutup oleh pembungkus.
  $aksi = if ($tahap -eq 'selama_run') { 'Continue' } else { 'SilentlyContinue' }
  $proses = @(Get-Process -ErrorAction $aksi)
  $temuan = Get-L8ProsesTerlarang -Proses $proses -AbaikanKategori $abaikan
  $kecuali = Get-L8ProsesDikecualikan -Proses $proses
  Note ("proses_terlarang_{0}=[{1}] dikecualikan=[{2}]" -f $tahap,
        (($temuan | ForEach-Object { $_.Nama }) -join ','), ($kecuali -join ','))
  return ,$temuan
}
function Baca-JamSebelumPengukuran {
  # Baca-saja: tanpa resync atau perubahan W32Time. Yang tidak terbaca ditulis TIDAK_TERUKUR, bukan ditebak.
  $boot = $sumber = $offset = 'TIDAK_TERUKUR'
  $coba = 0
  try {
    $event12 = @(Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-Kernel-General'; Id = 12 } -MaxEvents 1 -ErrorAction Stop)[0]
    $boot = $event12.TimeCreated.ToUniversalTime().ToString('o')
  } catch { }
  try {
    $status = (w32tm /query /status 2>&1) -join "`n"
    if ($status -match '(?m)^[ \t]*Source:[ \t]*([A-Za-z0-9.-]+)') {
      $sumber = $Matches[1]
      # Hanya sampel yang tidak terukur yang diulang. Nilai pertama yang terukur dicatat apa adanya.
      while ($offset -eq 'TIDAK_TERUKUR' -and $coba -lt 3) {
        if ($coba -gt 0) { Start-Sleep -Seconds 5 }
        $coba++
        $strip = (w32tm /stripchart "/computer:$sumber" /dataonly /samples:1 2>&1) -join "`n"
        if ($LASTEXITCODE -eq 0 -and $strip -match ',[ \t]*([+-][0-9]+[.,][0-9]+)s\s*\z') { $offset = $Matches[1].Replace(',', '.') }
      }
    }
  } catch { }
  return "event12_utc=$boot sumber=$sumber offset_s=$offset percobaan=$coba"
}
$temuanAwal = Periksa-Larangan 'awal'
Note "w32time_sebelum=$((sc.exe query w32time | Select-String STATE) -replace '\s+',' ')"
(w32tm /query /status 2>&1) | Out-File -Encoding utf8 (Join-Path $out 'w32tm_sebelum.txt')

$tolak = @()
foreach ($baris in @(Format-L8Temuan -Temuan $temuanAwal)) { $tolak += "proses terlarang $baris" }
if (-not $ReviewRef) { $tolak += 'ReviewRef kosong (review independen P1-01/02 belum disebut)' }
if (-not $EdrL8Ref) { $tolak += 'EdrL8Ref kosong (keputusan owner EDR-L8-01 belum disebut)' }
if ($head -ne $Sha) { $tolak += "HEAD $head bukan SHA kandidat" }
if ($dirty.Count -ne 0) { $tolak += 'worktree tidak bersih' }
if ($tolak.Count -gt 0) {
  foreach ($t in $tolak) { Note "DITOLAK: $t" }
  if (-not $UjiKering) { Finish 3 }
  Note 'uji kering: penolakan dicatat, paket L8 tetap tidak dijalankan'
}

Note "mulai_jeda delay_seconds=$DelaySeconds"
if ($DelaySeconds -gt 0) { Start-Sleep -Seconds $DelaySeconds -ErrorAction Stop }
Note "jeda tenang $TungguTenang dtk sebelum paket"
Start-Sleep -Seconds ([Math]::Max(0, $TungguTenang))
# Cek ulang tepat sebelum paket: proses latar peramban bisa hidup lagi selama jeda.
$temuanJeda = Periksa-Larangan 'sesudah_jeda'
if ($temuanJeda.Count -gt 0) {
  foreach ($baris in @(Format-L8Temuan -Temuan $temuanJeda)) { Note "DITOLAK (sesudah jeda): proses terlarang $baris" }
  if (-not $UjiKering) { Finish 3 }
}
Note "jam_sebelum_pengukuran $(Baca-JamSebelumPengukuran)"
if ($UjiKering) { Note 'UJI KERING: paket L8 tidak dipanggil'; Finish 0 }

# Cegah sleep hanya selama pembungkus hidup (bukan perubahan pengaturan daya permanen).
# Laptop owner: sleep AC 60 menit, hibernate 3 jam; run penuh bisa lebih lama tanpa input.
Add-Type -Namespace L8 -Name Daya -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
$prev = [L8.Daya]::SetThreadExecutionState([uint32]2147483649)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
Note "cegah_sleep_selama_run=$($prev -ne 0)"
$t0 = Get-Date
# Start-Process di PowerShell 5.1 tidak mengutip argumen; path berspasi dikutip manual.
$argv = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $package,
          '-Sha', $Sha, '-Venv', $Venv, '-Ulang', "$Ulang") + $(if ($Node) { @('-Node', $Node) } else { @() }) | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }
if ($KontrolHelipod) { $argv += '-KontrolHelipod' }
Note "mulai_pengukuran paket L8 termasuk preflight"
Note "perintah=powershell.exe $($argv -join ' ')"
$p = Start-Process -FilePath 'powershell.exe' -ArgumentList ($argv -join ' ') -NoNewWindow -PassThru `
       -RedirectStandardOutput (Join-Path $out 'stdout.txt') -RedirectStandardError (Join-Path $out 'stderr.txt')
$null = $p.Handle  # PS 5.1: tanpa handle tersimpan, ExitCode bisa kosong sesudah proses selesai
# Pantau proses terlarang selama run (tiap 5 dtk). Hanya mencatat; paket dibiarkan selesai.
$kontaminasi = @{}
while (-not $p.HasExited) {
  Start-Sleep -Seconds 5
  if ($p.HasExited) { break }
  # Kategori python diabaikan selama run: paket L8 sendiri menjalankan pytest, worker dan burner.
  Invoke-L8Pantau 'selama_run' {
    if (Update-L8Kontaminasi -Proses @(Get-Process) -Kontaminasi $kontaminasi) {
      $null = Periksa-Larangan 'selama_run' @('python')
    }
  }
}
$p.WaitForExit()
$code = $p.ExitCode
[L8.Daya]::SetThreadExecutionState([uint32]2147483648) | Out-Null  # ES_CONTINUOUS: kembalikan normal
Note ("paket_l8_exit={0} durasi={1:N0}s selesai_lokal={2}" -f $code, ((Get-Date) - $t0).TotalSeconds, (Get-Date).ToString('o'))
$folders = @(Get-ChildItem (Join-Path $env:USERPROFILE 'xauusd_evidence') -Directory -Filter 'l8_*' |
  Where-Object { $_.CreationTime -ge $t0.AddSeconds(-5) } | ForEach-Object Name)
Note "folder_bukti_paket=[$($folders -join ',')]"
Note "w32time_sesudah=$((sc.exe query w32time | Select-String STATE) -replace '\s+',' ')"
(w32tm /query /status 2>&1) | Out-File -Encoding utf8 (Join-Path $out 'w32tm_sesudah.txt')
Note 'L8 PASS hanya lewat review independen atas bukti + keputusan owner. Pembungkus tidak menilai.'
if ($kontaminasi.Count -gt 0) {
  $daftar = ($kontaminasi.Keys | Sort-Object | ForEach-Object { "$_=$($kontaminasi[$_])" }) -join ';'
  Note "TERKONTAMINASI: proses terlarang muncul selama run [$daftar]. Run ini BUKAN bukti L8 (exit paket=$code dicatat apa adanya). Jangan diulang otomatis."
  Finish 4
}
Finish $code
