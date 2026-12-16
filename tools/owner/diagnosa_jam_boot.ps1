<#
.SYNOPSIS
  CLK-BOOT-01 / B22: diagnosis jam Windows sesudah boot. READ-ONLY secara default.

.DESCRIPTION
  Mode default (tanpa -Ubah / -Pulihkan) hanya MEMBACA: tidak mengubah registry, layanan, trigger,
  jam, atau jaringan, dan tidak menjalankan resync. Jadi aman dijalankan kapan saja, termasuk saat
  mengukur B22 (pengukuran B22 sah hanya tanpa resync manual sejak restart).

  Yang dikumpulkan ke %USERPROFILE%\xauusd_evidence\clk_<stamp>\:
    garis_waktu.txt   boot (Kernel-General 12), inisialisasi jam dari RTC (25), perubahan jam (1),
                      start/stop layanan W32Time (SCM 7036/7040), semua event Time-Service sejak boot
                      (System + kanal Operational bila aktif), Wi-Fi tersambung (WLAN-AutoConfig 8001),
                      jaringan tersambung (NetworkProfile 10000)
    w32tm_*.txt       /query /status /verbose, /configuration, /peers /verbose, /source
    registry.txt      W32Time\Config, \Parameters, \TimeProviders\NtpClient (baca saja)
    layanan.txt       sc.exe qc / qtriggerinfo / queryex w32time
    jaringan.txt      profil koneksi, resolusi DNS tiap peer NtpServer, stripchart 3 sampel per peer
                      (stripchart hanya mengukur, tidak menyetel jam)
    analisis.txt      selisih waktu kunci + evaluasi hipotesis (lihat di bawah)
    SHA256SUMS.txt

  Hipotesis yang dievaluasi otomatis (data, bukan kesimpulan):
    H-POLL     sinkron pertama tertunda satu interval poll: (start W32Time -> NTP pertama) ~ 2^MinPollInterval
               (15 Des: 20:59:59 -> 21:17:05 = 1.026 dtk vs 2^10 = 1.024 dtk)
    H-BACKOFF  resolusi peer gagal lalu menunggu ResolvePeerBackoffMinutes (event 134/129 harus ada)
    H-NET      W32Time mulai sebelum jaringan tersambung (start W32Time < Wi-Fi/jaringan tersambung)
    H-RTC      offset awal sesudah boot cold berada di (-1, 0] dtk: RTC CMOS beresolusi 1 dtk
    H-SLEW     sesudah sinkron, offset dikoreksi bertahap (slew), bukan step (tidak ada event
               Kernel-General 1 dengan lompatan besar sesudah event 35)

  MODE UBAH (perubahan sistem; butuh persetujuan owner tertulis, TIDAK diasumsikan):
    -Ubah -Profil <nama> -Persetujuan "<ref keputusan owner, mis. OWN-2026MMDD-NN>"
    Syarat: PowerShell sebagai Administrator, ref persetujuan cocok pola OWN-YYYYMMDD-NN, dan owner
    mengetik ulang kalimat konfirmasi. Sebelum mengubah apa pun, skrip mengekspor key W32Time
    (reg export) dan trigger layanan ke folder bukti. Tidak ada resync otomatis.
    Profil (kandidat remediasi, belum terbukti native):
      poll-cepat     MinPollInterval=6 (64 dtk), MaxPollInterval=10. Sasaran: H-POLL.
      akurasi-tinggi Nilai panduan Microsoft "high accuracy": MinPollInterval=6, MaxPollInterval=6,
                     UpdateInterval=100, FrequencyCorrectRate=2. Sasaran: H-POLL + H-SLEW.
      trigger-jaringan  tambah trigger layanan start/networkon (W32Time ikut start saat IP tersedia).
                     Sasaran: H-NET.
    -Pulihkan <berkas .reg cadangan> -Persetujuan "<ref>": impor kembali cadangan (juga butuh admin
    dan konfirmasi ketik). Restart layanan W32Time sesudah ubah/pulihkan ditulis sebagai langkah owner,
    tidak dijalankan otomatis.

  Contoh (read-only, tanpa admin):
    powershell -NoProfile -ExecutionPolicy Bypass -File tools\owner\diagnosa_jam_boot.ps1
#>
param(
  [switch]$Ubah,
  [string]$Profil = '',
  [string]$Pulihkan = '',
  [string]$Persetujuan = '',
  [string]$Keluaran = ''
)

# ---------------------------------------------------------------------------
# Fungsi murni (dites di tools\owner\tests\uji_diagnosa_jam.ps1 tanpa Windows)
# ---------------------------------------------------------------------------

$script:ProfilJam = [ordered]@{
  'poll-cepat'     = [ordered]@{ 'Config\MinPollInterval' = 6; 'Config\MaxPollInterval' = 10 }
  'akurasi-tinggi' = [ordered]@{ 'Config\MinPollInterval' = 6; 'Config\MaxPollInterval' = 6;
                                 'Config\UpdateInterval' = 100; 'Config\FrequencyCorrectRate' = 2 }
}

function Test-RefPersetujuan([string]$ref) {
  return [bool]($ref -match '^OWN-20\d{6}-\d{2}\b')
}

function Get-EvaluasiJam {
  <#
    Masukan: hashtable stempel [datetime] atau $null: Boot, W32TimeStart, Jaringan, NtpPertama,
    SinkronPertama; angka: MinPollInterval, ResolvePeerBackoffMinutes, OffsetAwalDetik ([double] atau $null);
    boolean: AdaEventResolusiGagal, AdaStepSesudahSinkron. Keluaran: daftar baris teks.
  #>
  param([hashtable]$D)
  $baris = New-Object System.Collections.Generic.List[string]
  function Detik($a, $b) { if ($a -and $b) { [math]::Round(($b - $a).TotalSeconds, 1) } else { $null } }
  $bootKeW32 = Detik $D.Boot $D.W32TimeStart
  $bootKeNet = Detik $D.Boot $D.Jaringan
  $w32KeNtp = Detik $D.W32TimeStart $D.NtpPertama
  $netKeNtp = Detik $D.Jaringan $D.NtpPertama
  $bootKeSync = Detik $D.Boot $D.SinkronPertama
  $baris.Add("boot->w32time_start_s=$bootKeW32 boot->jaringan_s=$bootKeNet w32time->ntp_pertama_s=$w32KeNtp jaringan->ntp_pertama_s=$netKeNtp boot->sinkron_pertama_s=$bootKeSync")

  if ($null -ne $w32KeNtp -and $D.MinPollInterval) {
    $poll = [math]::Pow(2, [int]$D.MinPollInterval)
    $cocok = [math]::Abs($w32KeNtp - $poll) -le [math]::Max(30, 0.05 * $poll)
    $baris.Add(("H-POLL {0}: w32time->ntp_pertama {1} dtk vs 2^MinPollInterval {2} dtk" -f ($(if ($cocok) { 'COCOK' } else { 'TIDAK COCOK' })), $w32KeNtp, $poll))
  } else { $baris.Add('H-POLL TIDAK DAPAT DINILAI (stempel atau MinPollInterval tidak ada)') }

  if ($null -ne $w32KeNtp -and $D.ResolvePeerBackoffMinutes) {
    $backoff = 60 * [int]$D.ResolvePeerBackoffMinutes
    $dekat = [math]::Abs($w32KeNtp - $backoff) -le 60
    $status = if ($D.AdaEventResolusiGagal -and $dekat) { 'COCOK' } elseif ($D.AdaEventResolusiGagal) { 'SEBAGIAN (event resolusi gagal ada, jeda tidak cocok)' } else { 'TIDAK DIDUKUNG (tidak ada event 134/129 resolusi peer gagal)' }
    $baris.Add("H-BACKOFF ${status}: jeda $w32KeNtp dtk vs backoff $backoff dtk")
  } else { $baris.Add('H-BACKOFF TIDAK DAPAT DINILAI') }

  if ($D.W32TimeStart -and $D.Jaringan) {
    $sebelum = $D.W32TimeStart -lt $D.Jaringan
    $baris.Add(("H-NET {0}: W32Time start {1} jaringan tersambung" -f ($(if ($sebelum) { 'COCOK' } else { 'TIDAK COCOK' })), ($(if ($sebelum) { 'sebelum' } else { 'sesudah' }))))
  } else { $baris.Add('H-NET TIDAK DAPAT DINILAI (stempel jaringan tidak ada di log)') }

  if ($null -ne $D.OffsetAwalDetik) {
    $o = [double]$D.OffsetAwalDetik
    $baris.Add(("H-RTC {0}: offset awal {1} dtk (RTC beresolusi 1 dtk -> harapan (-1, 0])" -f ($(if ($o -gt -1 -and $o -le 0.05) { 'COCOK' } else { 'TIDAK COCOK' })), $o))
  } else { $baris.Add('H-RTC TIDAK DAPAT DINILAI (belum ada sampel offset sebelum sinkron)') }

  if ($D.SinkronPertama) {
    $baris.Add(("H-SLEW {0}" -f ($(if ($D.AdaStepSesudahSinkron) { 'TIDAK COCOK: ada step jam sesudah sinkron' } else { 'COCOK: tidak ada step sesudah sinkron (koreksi bertahap)' }))))
  } else { $baris.Add('H-SLEW TIDAK DAPAT DINILAI (belum sinkron)') }
  return ,$baris
}

function Get-OffsetStripchart([string[]]$Teks) {
  # Ambil offset (dtk) dari baris "hh:mm:ss, +00.0122577s"; abaikan baris error.
  $hasil = @()
  foreach ($t in $Teks) {
    if ($t -match ',\s*([+-]\d+\.\d+)s\s*$') { $hasil += [double]::Parse($Matches[1], [Globalization.CultureInfo]::InvariantCulture) }
  }
  return ,$hasil
}

if ($MyInvocation.InvocationName -eq '.') { return }   # di-dot-source oleh tes: berhenti di sini

# ---------------------------------------------------------------------------
# Eksekusi (Windows)
# ---------------------------------------------------------------------------
$ErrorActionPreference = 'Continue'
Set-StrictMode -Version Latest
$stamp = "$(Get-Date -Format 'yyyyMMdd-HHmmss')-$([Guid]::NewGuid().ToString('N').Substring(0,6))"
if (-not $Keluaran) { $Keluaran = Join-Path $env:USERPROFILE "xauusd_evidence\clk_$stamp" }
New-Item -ItemType Directory -Force $Keluaran | Out-Null
function Tulis([string]$berkas, $isi) { $isi | Out-File -Encoding utf8 -Append (Join-Path $Keluaran $berkas) }
function Selesai([int]$code) {
  Get-ChildItem $Keluaran -File | Where-Object Name -ne 'SHA256SUMS.txt' | ForEach-Object {
    "$((Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower())  $($_.Name)" } |
    Out-File -Encoding ascii (Join-Path $Keluaran 'SHA256SUMS.txt')
  Write-Host "Bukti: $Keluaran"
  exit $code
}
$key = 'HKLM:\SYSTEM\CurrentControlSet\Services\W32Time'

# ---- Mode ubah / pulihkan (gated) -----------------------------------------
if ($Ubah -or $Pulihkan) {
  $admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
             [Security.Principal.WindowsBuiltInRole]::Administrator)
  $alasan = @()
  if (-not (Test-RefPersetujuan $Persetujuan)) { $alasan += 'Persetujuan owner kosong/tidak berpola OWN-YYYYMMDD-NN' }
  if (-not $admin) { $alasan += 'bukan Administrator' }
  if ($Ubah -and $Profil -notin @('poll-cepat', 'akurasi-tinggi', 'trigger-jaringan')) { $alasan += '-Profil wajib: poll-cepat | akurasi-tinggi | trigger-jaringan' }
  if ($Ubah -and $Pulihkan) { $alasan += '-Ubah dan -Pulihkan tidak boleh bersamaan' }
  if ($Pulihkan -and -not (Test-Path $Pulihkan)) { $alasan += "berkas cadangan $Pulihkan tidak ada" }
  if ($alasan.Count) { foreach ($a in $alasan) { Write-Host "DITOLAK: $a"; Tulis 'ubah.txt' "DITOLAK: $a" }; Selesai 3 }
  $kalimat = if ($Ubah) { "UBAH W32TIME $Profil" } else { 'PULIHKAN W32TIME' }
  $ketik = Read-Host "Perubahan sistem atas persetujuan [$Persetujuan]. Ketik persis: $kalimat"
  if ($ketik -cne $kalimat) { Write-Host 'Dibatalkan: kalimat konfirmasi tidak cocok.'; Tulis 'ubah.txt' 'DIBATALKAN konfirmasi'; Selesai 3 }
  $cadangan = Join-Path $Keluaran 'cadangan_w32time.reg'
  & reg.exe export 'HKLM\SYSTEM\CurrentControlSet\Services\W32Time' $cadangan /y | Out-Null
  (& sc.exe qtriggerinfo w32time 2>&1) | Out-File -Encoding utf8 (Join-Path $Keluaran 'cadangan_trigger.txt')
  Tulis 'ubah.txt' "persetujuan=$Persetujuan admin=$admin cadangan=$cadangan sha256=$((Get-FileHash $cadangan).Hash.ToLower())"
  if ($Pulihkan) {
    & reg.exe import $Pulihkan 2>&1 | ForEach-Object { Tulis 'ubah.txt' "reg import: $_" }
    Tulis 'ubah.txt' "DIPULIHKAN dari $Pulihkan"
  } elseif ($Profil -eq 'trigger-jaringan') {
    (& sc.exe triggerinfo w32time start/networkon stop/networkoff 2>&1) | ForEach-Object { Tulis 'ubah.txt' "sc triggerinfo: $_" }
  } else {
    foreach ($item in $script:ProfilJam[$Profil].GetEnumerator()) {
      $sub, $nama = $item.Key -split '\\'
      $path = Join-Path $key $sub
      $lama = (Get-ItemProperty -Path $path -Name $nama -ErrorAction SilentlyContinue).$nama
      Set-ItemProperty -Path $path -Name $nama -Value ([int]$item.Value) -Type DWord
      Tulis 'ubah.txt' "$($item.Key): $lama -> $($item.Value)"
    }
  }
  Tulis 'ubah.txt' 'Langkah owner berikutnya (tidak otomatis): restart laptop, lalu jalankan skrip ini lagi TANPA argumen dan bandingkan analisis.txt.'
  Write-Host 'Selesai. Tidak ada resync atau restart layanan otomatis. Lihat ubah.txt.'
  Selesai 0
}

# ---- Mode baca -------------------------------------------------------------
Write-Host '[CLK] mode READ-ONLY: tidak ada perubahan registry/layanan/jam.'
$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
Tulis 'analisis.txt' "dibuat_lokal=$((Get-Date).ToString('o')) boot=$($boot.ToString('o')) mode=read-only"

$events = @()
$filters = @(
  @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-Kernel-General'; Id = 1, 12, 13, 25 },
  @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-Time-Service' },
  @{ LogName = 'System'; ProviderName = 'Service Control Manager'; Id = 7036, 7040, 7045 },
  @{ LogName = 'Microsoft-Windows-Time-Service/Operational' },
  @{ LogName = 'Microsoft-Windows-WLAN-AutoConfig/Operational'; Id = 8001, 8003 },
  @{ LogName = 'Microsoft-Windows-NetworkProfile/Operational'; Id = 10000, 10001 }
)
foreach ($f in $filters) {
  $f.StartTime = $boot.AddMinutes(-2)
  try { $events += @(Get-WinEvent -FilterHashtable $f -ErrorAction Stop) }
  catch { Tulis 'garis_waktu.txt' "# tidak terbaca: $($f.LogName) $($f.ProviderName) ($($_.Exception.Message))" }
}
$events = @($events | Sort-Object TimeCreated)
foreach ($e in $events) {
  $msg = ($e.Message -replace '\s+', ' ')
  if ($e.ProviderName -eq 'Service Control Manager' -and $msg -notmatch 'Windows Time|W32Time') { continue }
  Tulis 'garis_waktu.txt' ("{0} {1} id={2} {3}" -f $e.TimeCreated.ToString('o'), $e.ProviderName, $e.Id, $msg)
}

foreach ($q in @(@('status', '/query', '/status', '/verbose'), @('configuration', '/query', '/configuration'),
                 @('peers', '/query', '/peers', '/verbose'), @('source', '/query', '/source'))) {
  (& w32tm.exe $q[1..($q.Count - 1)] 2>&1) | Out-File -Encoding utf8 (Join-Path $Keluaran "w32tm_$($q[0]).txt")
}
foreach ($sub in 'Config', 'Parameters', 'TimeProviders\NtpClient') {
  Tulis 'registry.txt' "[$sub]"
  $props = Get-ItemProperty -Path (Join-Path $key $sub) -ErrorAction SilentlyContinue
  if ($props) { $props.PSObject.Properties | Where-Object Name -notlike 'PS*' | ForEach-Object { Tulis 'registry.txt' "$($_.Name)=$($_.Value)" } }
}
foreach ($c in @('qc', 'qtriggerinfo', 'queryex')) { Tulis 'layanan.txt' "## sc.exe $c w32time"; Tulis 'layanan.txt' (& sc.exe $c w32time 2>&1) }

$cfg = Get-ItemProperty -Path (Join-Path $key 'Config') -ErrorAction SilentlyContinue
$par = Get-ItemProperty -Path (Join-Path $key 'Parameters') -ErrorAction SilentlyContinue
$ntpc = Get-ItemProperty -Path (Join-Path $key 'TimeProviders\NtpClient') -ErrorAction SilentlyContinue
$peers = @()
if ($par -and $par.PSObject.Properties['NtpServer']) { $peers = @(($par.NtpServer -split '\s+') | Where-Object { $_ } | ForEach-Object { ($_ -split ',')[0] }) }
Tulis 'jaringan.txt' (Get-NetConnectionProfile -ErrorAction SilentlyContinue | Format-List Name, NetworkCategory, IPv4Connectivity | Out-String)
$offsets = @()
foreach ($peer in $peers) {
  Tulis 'jaringan.txt' "## $peer"
  try { Tulis 'jaringan.txt' (Resolve-DnsName $peer -Type A -ErrorAction Stop | Select-Object -First 3 | ForEach-Object { "A $($_.IPAddress)" }) }
  catch { Tulis 'jaringan.txt' "DNS GAGAL: $($_.Exception.Message)" }
  $strip = @(& w32tm.exe /stripchart "/computer:$peer" /dataonly /samples:3 2>&1 | ForEach-Object { "$_" })
  Tulis 'jaringan.txt' $strip
  $offsets += Get-OffsetStripchart $strip
}

function Pertama($pred) { $e = @($events | Where-Object $pred | Select-Object -First 1); if ($e.Count) { $e[0].TimeCreated } else { $null } }
$w32Start = Pertama { $_.ProviderName -eq 'Service Control Manager' -and $_.Id -eq 7036 -and ($_.Message -match 'Windows Time') -and ($_.Message -match 'running') }
if (-not $w32Start) { $w32Start = Pertama { $_.ProviderName -eq 'Microsoft-Windows-Time-Service' } }
$net = Pertama { ($_.LogName -like '*WLAN-AutoConfig*' -and $_.Id -eq 8001) -or ($_.LogName -like '*NetworkProfile*' -and $_.Id -eq 10000) }
$ntp1 = Pertama { $_.ProviderName -eq 'Microsoft-Windows-Time-Service' -and $_.Id -eq 37 }
$sync1 = Pertama { $_.ProviderName -eq 'Microsoft-Windows-Time-Service' -and $_.Id -eq 35 }
$resolveFail = @($events | Where-Object { $_.ProviderName -eq 'Microsoft-Windows-Time-Service' -and $_.Id -in 129, 134 }).Count -gt 0
$step = $false
if ($sync1) { $step = @($events | Where-Object { $_.ProviderName -eq 'Microsoft-Windows-Kernel-General' -and $_.Id -eq 1 -and $_.TimeCreated -gt $sync1 }).Count -gt 0 }
$offsetAwal = $null
$status = Get-Content (Join-Path $Keluaran 'w32tm_status.txt') -ErrorAction SilentlyContinue
if (($status -join ' ') -match 'Local CMOS Clock' -and $offsets.Count) { $offsetAwal = ($offsets | Measure-Object -Average).Average }

$d = @{ Boot = $boot; W32TimeStart = $w32Start; Jaringan = $net; NtpPertama = $ntp1; SinkronPertama = $sync1
        MinPollInterval = $(if ($cfg -and $cfg.PSObject.Properties['MinPollInterval']) { $cfg.MinPollInterval } else { $null })
        ResolvePeerBackoffMinutes = $(if ($ntpc -and $ntpc.PSObject.Properties['ResolvePeerBackoffMinutes']) { $ntpc.ResolvePeerBackoffMinutes } else { $null })
        OffsetAwalDetik = $offsetAwal; AdaEventResolusiGagal = $resolveFail; AdaStepSesudahSinkron = $step }
foreach ($b in (Get-EvaluasiJam -D $d)) { Tulis 'analisis.txt' $b; Write-Host "[CLK] $b" }
if ($offsets.Count) {
  $maks = ($offsets | ForEach-Object { [math]::Abs($_) } | Measure-Object -Maximum).Maximum
  $b22 = if ($maks -lt 0.1) { 'TERPENUHI' } else { 'TIDAK TERPENUHI' }
  Tulis 'analisis.txt' "offset_stripchart_n=$($offsets.Count) maks_abs_s=$([math]::Round($maks, 4)) B22(<0,1 s)=$b22 (sah hanya tanpa resync manual sejak restart)"
  Write-Host "[CLK] offset maks $([math]::Round($maks, 4)) s; B22 $b22"
}
Selesai 0
