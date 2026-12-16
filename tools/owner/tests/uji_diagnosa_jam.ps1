<#
  Tes fungsi murni tools\owner\diagnosa_jam_boot.ps1 (CLK-BOOT-01) memakai stempel bukti 15 Des.
  Jalan di PowerShell 5.1 dan 7, tanpa Windows Event Log dan tanpa mengubah sistem.
#>
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$owner = Split-Path -Parent $PSScriptRoot
. (Join-Path $owner 'diagnosa_jam_boot.ps1')
$gagal = 0
function Cek([string]$nama, [bool]$ok) { if ($ok) { Write-Host "LULUS  $nama" } else { Write-Host "GAGAL  $nama"; $script:gagal++ } }
function T([string]$s) { [datetime]::Parse($s, [Globalization.CultureInfo]::InvariantCulture) }

# Bukti 15 Des (1_event_w32time_sejak_boot.txt, 1b_pantau_sinkron_otomatis.txt, b22 registry).
$d15 = @{ Boot = (T '2026-12-15T20:57:12'); W32TimeStart = (T '2026-12-15T20:59:59'); Jaringan = $null
          NtpPertama = (T '2026-12-15T21:17:05'); SinkronPertama = (T '2026-12-15T21:17:19')
          MinPollInterval = 10; ResolvePeerBackoffMinutes = 15; OffsetAwalDetik = -0.6329
          AdaEventResolusiGagal = $false; AdaStepSesudahSinkron = $false }
$h = (Get-EvaluasiJam -D $d15) -join "`n"
Cek 'selisih kunci dihitung (167 s, 1026 s, 1207 s)' ($h -match 'boot->w32time_start_s=167 ' -and $h -match 'w32time->ntp_pertama_s=1026 ' -and $h -match 'boot->sinkron_pertama_s=1207')
Cek 'H-POLL cocok (1026 vs 1024)' ($h -match 'H-POLL COCOK')
Cek 'H-BACKOFF tidak didukung tanpa event 134/129' ($h -match 'H-BACKOFF TIDAK DIDUKUNG')
Cek 'H-NET tidak dapat dinilai tanpa stempel jaringan' ($h -match 'H-NET TIDAK DAPAT DINILAI')
Cek 'H-RTC cocok untuk -0,63 s' ($h -match 'H-RTC COCOK')
Cek 'H-SLEW cocok tanpa step' ($h -match 'H-SLEW COCOK')

# Variasi: backoff dengan event resolusi gagal, jaringan sesudah W32Time, offset positif besar.
$d2 = $d15.Clone(); $d2.NtpPertama = (T '2026-12-15T21:15:00'); $d2.AdaEventResolusiGagal = $true
$d2.Jaringan = (T '2026-12-15T21:01:10'); $d2.OffsetAwalDetik = 1.7; $d2.AdaStepSesudahSinkron = $true
$h2 = (Get-EvaluasiJam -D $d2) -join "`n"
Cek 'H-BACKOFF cocok bila event ada dan jeda ~900 s' ($h2 -match 'H-BACKOFF COCOK')
Cek 'H-POLL tidak cocok (901 vs 1024)' ($h2 -match 'H-POLL TIDAK COCOK')
Cek 'H-NET cocok bila W32Time start sebelum jaringan' ($h2 -match 'H-NET COCOK')
Cek 'H-RTC tidak cocok untuk +1,7 s' ($h2 -match 'H-RTC TIDAK COCOK')
Cek 'H-SLEW tidak cocok bila ada step' ($h2 -match 'H-SLEW TIDAK COCOK')

# Belum sinkron sama sekali: tidak melempar.
$d3 = @{ Boot = (T '2026-12-15T20:57:12'); W32TimeStart = $null; Jaringan = $null; NtpPertama = $null; SinkronPertama = $null
         MinPollInterval = $null; ResolvePeerBackoffMinutes = $null; OffsetAwalDetik = $null; AdaEventResolusiGagal = $false; AdaStepSesudahSinkron = $false }
$h3 = (Get-EvaluasiJam -D $d3) -join "`n"
Cek 'data kosong dinilai TIDAK DAPAT DINILAI' (([regex]::Matches($h3, 'TIDAK DAPAT DINILAI')).Count -eq 5)

# Stripchart parser (format w32tm, termasuk baris error 0x800705B4).
$strip = @('Tracking pool.ntp.org [1.2.3.4:123].', '20:26:06, +00.0122577s', '20:26:15, error: 0x800705B4', '20:26:12, -00.0482132s')
$o = Get-OffsetStripchart $strip
Cek 'stripchart: 2 offset, error diabaikan' ($o.Count -eq 2 -and [math]::Abs($o[1] + 0.0482132) -lt 1e-9)

# Persetujuan: pola wajib, tidak bisa diisi sembarang.
Cek 'ref persetujuan valid' (Test-RefPersetujuan 'OWN-20261216-03 owner setuju profil poll-cepat')
Cek 'ref persetujuan kosong ditolak' (-not (Test-RefPersetujuan ''))
Cek 'ref persetujuan sembarang ditolak' (-not (Test-RefPersetujuan 'ya setuju'))

# Profil hanya menyentuh nilai yang didokumentasikan.
Cek 'profil poll-cepat hanya Min/MaxPollInterval' ((@($script:ProfilJam['poll-cepat'].Keys) -join ',') -eq 'Config\MinPollInterval,Config\MaxPollInterval')
$src = Get-Content -Raw (Join-Path $owner 'diagnosa_jam_boot.ps1')
Cek 'mode baca tidak memanggil resync' ($src -notmatch '/resync')
Cek 'perubahan hanya di blok gated' (([regex]::Matches($src, 'Set-ItemProperty|reg\.exe import|triggerinfo w32time start')).Count -eq 3)

if ($gagal -gt 0) { Write-Host "$gagal tes GAGAL"; exit 1 }
Write-Host 'Semua tes lulus'; exit 0
