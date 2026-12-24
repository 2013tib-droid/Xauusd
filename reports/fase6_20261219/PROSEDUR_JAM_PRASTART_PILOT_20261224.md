# Prosedur jam pra-start pilot (draft, 24 Des 2026)

**DRAFT, HOLD. Bukan izin operasi VPS, reboot atau pilot.** Belum direview IQA dan belum pernah dijalankan di VPS. Owner hanya mengizinkan penyusunannya. B22 untuk pilot tetap terbuka, dan pilot serta trading tetap NO-GO.

Ini gerbang jam kedua dari [syarat IQA butir 5a](https://github.com/2013tib-droid/Xauusd/pull/210#issuecomment-8034842167). Gerbang pertama, wrapper collector, ada di [#213](https://github.com/2013tib-droid/Xauusd/pull/213).

## 1. Mengapa perlu

Pilot dijalankan langsung lewat CLI, jadi tidak melewati gerbang jam di wrapper. CLI hanya membandingkan jam dengan header `Date` dari dua situs HTTPS. Header itu hanya teliti sampai satu detik, dan toleransinya 0,75 s ditambah setengah waktu bolak-balik. Jadi jam yang meleset 0,2 s selalu lolos lapis ini, dan yang meleset 0,5 s masih bisa lolos. Pemeriksaan di sini menutup celah itu. **Atestasi CLI tetap wajib sebagai lapis kedua.**

Pemeriksaan ini baca-saja. Hasilnya `LOLOS` hanya bila semua syarat terpenuhi. Data yang tidak terbaca berarti `TOLAK`.

| Syarat IQA | Cara diperiksa | Kode penolakan |
|---|---|---|
| Sumber adalah peer di config, Leap sah (0–2) | Fungsi jam `a7fea90`, sama dengan wrapper dan Health | `BELUM_SINKRON` |
| \|offset\| < 0,1 s | Satu pengukuran ke peer pertama. Batasnya nilai terkecil antara 0,1 dan `TargetOffsetS`, dan tepat 0,1 ditolak | `OFFSET_BESAR`, `OFFSET_TAK_TERUKUR` |
| Sinkron terakhir sesudah boot | `Last Successful Sync Time` lebih baru daripada Event 12 dan tidak di masa depan | `SINKRON_SEBELUM_BOOT`, `SINKRON_DI_MASA_DEPAN`, `WAKTU_SINKRON_TAK_TERBACA` |
| > 600 s sesudah Event 12 | Umur Event 12 **dan** lama menyala dari Windows | `BOOT_TERLALU_BARU`, `BOOT_TAK_TERBACA` |

Lama menyala adalah tambahan penyusun. Event 12 dicap dengan jam sebelum dikoreksi, jadi umurnya bisa salah bila jam awal guest meleset jauh. Tambahan ini hanya bisa memperketat.

## 2. Skrip

Simpan sebagai `C:\QuantLab\tools\prastart.ps1`. Jalankan dengan Windows PowerShell 5.1 sebagai `quantlab`, yaitu akun yang juga menjalankan pilot.

<!-- blok:prastart -->
```powershell
param(
    [Parameter(Mandatory = $true)][ValidateSet('UJI', 'T-30', 'START', 'AKHIR')][string]$Label,
    [Parameter(Mandatory = $true)][string]$Folder
)
$ErrorActionPreference = 'Stop'
$sha = 'a7fea9020f2fbc3006cd9aa672c1330276ea4216'
$config = 'C:\QuantLab\config\vps.config.psd1'
$inv = [Globalization.CultureInfo]::InvariantCulture
$utcGaya = [Globalization.DateTimeStyles]::AdjustToUniversal -bor [Globalization.DateTimeStyles]::AssumeUniversal
$simulasi = [bool]$env:QUANTLAB_VPS_FACTS
if ($simulasi -and $Label -ne 'UJI') { throw 'SIMULASI_HANYA_UNTUK_UJI' }
if (-not (Test-Path -LiteralPath $Folder -PathType Container)) { throw 'FOLDER_TIDAK_ADA' }
$c = Import-PowerShellDataFile -LiteralPath $config
$cur = Get-Content -LiteralPath (Join-Path $c.Paths.State 'current.json') -Raw | ConvertFrom-Json
$wt = Join-Path $c.Paths.Worktrees $sha.Substring(0, 12)
if ($c.Candidate.Sha -ne $sha -or $cur.sha -ne $sha -or $cur.worktree -ne $wt) { throw 'KANDIDAT_BERBEDA' }
Import-Module (Join-Path $wt 'deployment\vps\scripts\QuantLabVps.psm1') -Force
$null = Initialize-QlContext -ConfigPath $config
$batas = [math]::Min(0.1, [double]$c.Time.TargetOffsetS)

$boot = $null
try { $boot = [datetime]::Parse("$(Get-QlSeriesBootUtc)", $inv, $utcGaya) } catch { }
$nyala = Get-QlFact 'UptimeS' { $o = Get-CimInstance Win32_OperatingSystem; ($o.LocalDateTime - $o.LastBootUpTime).TotalSeconds }
$jam = Get-QlClockStatus
$status = "$(Get-QlFact 'W32TimeStatus' { (w32tm /query /status) -join "`n" })"
$teksSinkron = if ($status -match '(?m)^[ \t]*Last Successful Sync Time:[ \t]*([^\r\n]+)') { $Matches[1].Trim() } else { '' }
$sinkron = $null
# w32tm menulis waktu lokal dengan format regional akun ini.
try { $sinkron = [datetime]::Parse($teksSinkron, [Globalization.CultureInfo]::CurrentCulture, [Globalization.DateTimeStyles]::AssumeLocal).ToUniversalTime() } catch { }
$kini = Get-QlUtcNow

$alasan = @()
if ($null -eq $boot -or $null -eq $nyala) { $alasan += 'BOOT_TAK_TERBACA' }
elseif (($kini - $boot).TotalSeconds -le 600 -or [double]$nyala -le 600) { $alasan += 'BOOT_TERLALU_BARU' }
if (-not $jam.Synced) { $alasan += 'BELUM_SINKRON' }
if ($null -eq $jam.OffsetS) { $alasan += 'OFFSET_TAK_TERUKUR' }
elseif (-not ([math]::Abs([double]$jam.OffsetS) -lt $batas)) { $alasan += 'OFFSET_BESAR' }
if ($null -eq $sinkron) { $alasan += 'WAKTU_SINKRON_TAK_TERBACA' }
elseif ($sinkron -gt $kini) { $alasan += 'SINKRON_DI_MASA_DEPAN' }
elseif ($null -ne $boot -and $sinkron -le $boot) { $alasan += 'SINKRON_SEBELUM_BOOT' }

$hasil = if ($alasan.Count) { 'TOLAK' } else { 'LOLOS' }
if ($simulasi) { $hasil = "SIMULASI_$hasil" }
$catatan = [ordered]@{
    utc = $kini.ToString('o'); label = $Label; hasil = $hasil; alasan = ($alasan -join ' ')
    event12_utc = $(if ($boot) { $boot.ToString('o') }); nyala_s = $nyala
    sumber = $jam.Source; leap = $jam.Leap; offset_s = $jam.OffsetS; batas_s = $batas
    sinkron_utc = $(if ($sinkron) { $sinkron.ToString('o') }); sinkron_teks = $teksSinkron
    format = [Globalization.CultureInfo]::CurrentCulture.Name; zona = [TimeZoneInfo]::Local.Id
}
$baris = $catatan | ConvertTo-Json -Compress
[IO.File]::AppendAllText((Join-Path $Folder 'prastart.jsonl'), $baris + "`n")
Write-Host $baris
# 0 hanya untuk LOLOS nyata. Simulasi tidak pernah keluar dengan 0.
if ($simulasi) { exit 3 }
if ($alasan.Count) { exit 2 }
exit 0
```

Cocokkan isinya dengan versi yang disetujui. Akhir baris disamakan dulu, jadi cara menyalin tidak berpengaruh:

```powershell
$t = ([IO.File]::ReadAllText('C:\QuantLab\tools\prastart.ps1') -replace "`r", '').Trim()
-join ([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($t)) | ForEach-Object { $_.ToString('x2') })
# harus: 9d20ca76acc5bbb5382971374d738f48b610184ee0c2c3509ce0dfa4507ebf2f
```

## 3. Bukti di host, sebelum pilot

Perlu izin owner untuk menyimpan skrip dan menjalankan pembacaan ini. Bagian B memakai **reboot yang sama** dengan [#213](https://github.com/2013tib-droid/Xauusd/pull/213), jadi kedua prosedur harus sudah disetujui sebelum reboot itu. Dokumen ini tidak menambah reboot.

### A. Simulasi di PowerShell 5.1 host, sebelum reboot

Mode simulasi yang sudah ada di modul memberi data buatan ke skrip. Jam host tidak disentuh. Ini membuktikan logika penolakan di PowerShell host, **bukan** keadaan jam.

<!-- blok:simulasi -->
```powershell
$ErrorActionPreference = 'Stop'
$c = Import-PowerShellDataFile -LiteralPath 'C:\QuantLab\config\vps.config.psd1'
$bukti = Join-Path $c.Paths.Evidence ('prastart-uji-' + (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ'))
New-Item -ItemType Directory -Path $bukti | Out-Null
$peer = ($c.Time.NtpServers -split '\s+')[0]
$k = [datetime]::UtcNow; $k = $k.AddTicks(-($k.Ticks % [TimeSpan]::TicksPerSecond))
$kasus = @(
    @('LOLOS', @{}), @('LOLOS', @{ boot = 601; nyala = 601; sinkron = 60 }),
    @('BOOT_TERLALU_BARU', @{ boot = 600; sinkron = 60 }), @('BOOT_TERLALU_BARU', @{ nyala = 600 }), @('BOOT_TAK_TERBACA', @{ nyala = $null }),
    @('BELUM_SINKRON', @{ leap = '3(not synchronized)' }), @('BELUM_SINKRON', @{ sumber = 'Local CMOS Clock' }),
    @('OFFSET_BESAR', @{ offset = 0.1 }), @('OFFSET_BESAR', @{ offset = -0.1 }), @('OFFSET_TAK_TERUKUR', @{ offset = $null }),
    @('SINKRON_SEBELUM_BOOT', @{ sinkron = 7300 }), @('SINKRON_DI_MASA_DEPAN', @{ sinkron = -3600 }), @('WAKTU_SINKRON_TAK_TERBACA', @{ teks = 'unspecified' })
)
$beda = 0
try {
    $env:QUANTLAB_VPS_FACTS = Join-Path $bukti 'fakta.json'
    foreach ($x in $kasus) {
        $n = @{ boot = 7200; nyala = 7200; leap = '0(no warning)'; sumber = $peer; offset = 0.002; sinkron = 300; teks = '' }
        foreach ($i in $x[1].Keys) { $n[$i] = $x[1][$i] }
        $teks = if ($n.teks) { $n.teks } else { $k.AddSeconds(-$n.sinkron).ToLocalTime().ToString([Globalization.CultureInfo]::CurrentCulture) }
        $f = @{ UtcNow = $k.ToString('o'); LastBootUtc = $k.AddSeconds(-$n.boot).ToString('o'); UptimeS = $n.nyala; ClockOffsetS = $n.offset
            W32TimeStatus = "Leap Indicator: $($n.leap)`nLast Successful Sync Time: $teks`nSource: $($n.sumber)" }
        [IO.File]::WriteAllText($env:QUANTLAB_VPS_FACTS, ($f | ConvertTo-Json))
        $null = powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\QuantLab\tools\prastart.ps1' -Label UJI -Folder $bukti
        $kode = $LASTEXITCODE
        $r = Get-Content (Join-Path $bukti 'prastart.jsonl') | Select-Object -Last 1 | ConvertFrom-Json
        $dapat = if ($r.hasil -eq 'SIMULASI_LOLOS') { 'LOLOS' } else { $r.alasan }
        $ok = $dapat -eq $x[0] -and $kode -eq 3
        if (-not $ok) { $beda++ }
        '{0} harap={1} dapat={2} exit={3}' -f $(if ($ok) { 'COCOK' } else { 'BEDA ' }), $x[0], $dapat, $kode
    }
} finally { Remove-Item Env:\QUANTLAB_VPS_FACTS }
"kasus=$($kasus.Count) beda=$beda"
```

Harus `kasus=13 beda=0`. Bila tidak, **STOP** dan laporkan. Jangan mengubah skrip di host.

Lalu jalankan sekali tanpa simulasi. Pada host yang sudah lama menyala, hasilnya harus `LOLOS`. Ini memastikan akun `quantlab` bisa membaca semua datanya, dan format tanggal `w32tm` terbaca benar.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\QuantLab\tools\prastart.ps1 -Label UJI -Folder $bukti
```

### B. Sesudah reboot #213

Pakai jendela PowerShell kedua, **sesudah** `uji.ps1` berjalan dan MT5 terbuka, supaya tidak memperlambat bukti #213. Isi `$bukti` dengan folder dari bagian A.

1. **Penolakan alami.** Jalankan perintah di atas sebelum 600 s sesudah boot. Hasilnya harus `TOLAK` dengan `BOOT_TERLALU_BARU`. Kode lain boleh ikut muncul.
2. **Lolos alami.** Tunggu minimal 11 menit sesudah boot, lalu jalankan lagi. Bila `TOLAK`, ikuti tabel di §4.
3. **Cek silang.** Segera sesudah `LOLOS`, simpan keluaran mentah untuk dibandingkan IQA:

```powershell
$peer = (Import-PowerShellDataFile 'C:\QuantLab\config\vps.config.psd1').Time.NtpServers -split '\s+' | ForEach-Object { ($_ -split ',')[0] }
& { w32tm /query /status; foreach ($p in $peer) { "== $p"; w32tm /stripchart "/computer:$p" /dataonly /samples:5 } } | Tee-Object (Join-Path $bukti 'cek-silang.txt')
```

### Penilaian oleh IQA

**TERBUKTI** hanya bila simulasi `beda=0`, penolakan alami dan lolos alami sama-sama teramati, dan cek silang cocok (sumber, Leap, waktu sinkron, serta offset di bawah 0,1 s). Selain itu **BELUM TERBUKTI** dan pilot tetap HOLD.

Bila langkah B.1 terlambat, jangan reboot lagi. Penolakan lain (sumber, Leap, offset, waktu sinkron) hanya terbukti lewat simulasi, kecuali kebetulan ikut muncul di B.1. Memancingnya dengan mengubah jam dilarang. IQA menentukan apakah itu cukup.

## 4. Pemakaian pada hari pilot

Hanya sesudah mandat pilot ditandatangani. Folder yang dipakai adalah folder privat sesi pilot.

| Kapan | Label | Bila `LOLOS` |
|---|---|---|
| 30 menit sebelum start | `T-30` | Lanjut persiapan. Ini belum izin start |
| Tepat sebelum start | `START` | Start langsung di baris berikutnya |
| Sesudah collector berhenti | `AKHIR` | Catat. `TOLAK` di sini dilaporkan ke IQA untuk menilai data sesi |

Pemeriksaan `START` harus satu blok dengan perintah start, supaya tidak ada jeda di antaranya:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\QuantLab\tools\prastart.ps1 -Label START -Folder $private
if ($LASTEXITCODE -ne 0) { throw 'JAM_BELUM_SIAP: jangan start' }
# baris berikutnya: perintah start dari runbook pilot §4
```

**Runbook pilot belum memuat baris ini.** Baris itu perlu masuk ke §4 [runbook pilot](../PROGRES8_PILOT_DEMO_HELIPOD_C_RUNBOOK_20261219.md) lewat PR runbook tersendiri. Sampai itu merge, pilot HOLD.

**Bila `TOLAK`:**

| Alasan | Tindakan |
|---|---|
| `BOOT_TERLALU_BARU`, atau dalam 600 s pertama sesudah boot | Tunggu, lalu periksa lagi |
| Hanya `OFFSET_TAK_TERUKUR` | Ukur lagi **satu kali** sesudah 60 s, sama dengan aturan ukur ulang B22. Gagal lagi berarti tidak start |
| `BELUM_SINKRON` atau `SINKRON_SEBELUM_BOOT` | Tunggu selama masih di jendela izin. Jangan memperpanjang jendela |
| `OFFSET_BESAR` lebih dari 600 s sesudah boot | **Tidak start hari itu.** Laporkan ke IQA. Jangan mengulang sampai lolos |
| Alasan lain atau skrip galat | Tidak start. Laporkan |

Semua hasil tersimpan di `prastart.jsonl`, termasuk yang ditolak. **Dilarang:** resync, mengubah jam, peer, batas atau skrip, dan menghapus baris.

## 5. Batas

- Pemeriksaan hanya berlaku pada saat dijalankan. **Selama pilot, batas 0,1 s tidak ditegakkan otomatis.** Health mencatat WARN jam tiap 5 menit, dan operator menanganinya menurut runbook pilot §5. CLI hanya menghentikan sesi untuk selisih yang lebih besar.
- `LOLOS` tidak menutup B22, tidak mengganti V1b, dan bukan izin pilot.
- Offset diukur ke peer pertama di config, yang bisa berbeda dari sumber aktif.
- Umur sinkron terakhir hanya dicatat. IQA tidak menetapkan batasnya, jadi skrip tidak menambahkannya.
- Skrip baru diuji di Linux dengan PowerShell 7. Belum diuji di Windows PowerShell 5.1 atau di VPS.
- Prosedur gugur bila kandidat bukan `a7fea90`, atau bila modul jam atau blok `Time` di config berubah.

## 6. Izin owner (belum diisi)

~~~text
Saya mengizinkan bukti jam pra-start menurut PROSEDUR_JAM_PRASTART_PILOT_20261224.md §3.
SHA prosedur yang disetujui IQA : ____________________  Tautan IQA: ____________________
Termasuk: menyimpan prastart.ps1, simulasi, dan pembacaan jam sebelum serta sesudah reboot #213.
Tidak termasuk: reboot tambahan, resync, perubahan jam atau config, collector, pilot.
Tanggal / tautan komentar owner : ____________________
~~~
