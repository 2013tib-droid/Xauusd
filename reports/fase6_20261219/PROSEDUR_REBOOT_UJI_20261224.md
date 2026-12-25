# Prosedur reboot uji: V8 dan gerbang jam collector (draft, 24 Des 2026)

**DRAFT, HOLD. Bukan izin reboot atau operasi VPS.** Belum direview IQA dan belum pernah dijalankan di VPS. Owner hanya mengizinkan penyusunannya. B22d belum berjalan dan tidak dianggap lulus. S15, V0a dan L8 HOLD, pilot dan trading NO-GO.

Ini tahap 9 di [rencana sesudah B22d](https://github.com/2013tib-droid/Xauusd/pull/210), menurut [syarat IQA butir 5a](https://github.com/2013tib-droid/Xauusd/pull/210#issuecomment-8034842167) dan [catatan IQA §4](https://github.com/2013tib-droid/Xauusd/pull/210#issuecomment-8036027141).

## 1. Yang dibuktikan

| | Pertanyaan | Bukti |
|---|---|---|
| **A. V8** | Sesudah reboot, login dan RDP diputus, apakah collector tetap mati tanpa mandat? | Wrapper menjawab `NO_MANDATE`. Task Collector produksi tetap nonaktif tanpa proses |
| **B. Gerbang jam** | Apakah wrapper menunggu selagi jam belum siap, dan baru membuka sesudah jam siap? | Pencatat jam terpisah, lama tunggu wrapper, lalu `WOULD_START` |
| **C. Health** | Apakah Health pulih sendiri? | Dua catatan OK berurutan tanpa campur tangan |

"Jam siap" memakai aturan wrapper `a7fea90` apa adanya: sumber adalah peer di config, Leap 0–2, dan |offset| ≤ `TargetOffsetS` (0,1 s).

**Tidak dibuktikan di sini:**
- **Gerbang jam kedua, yaitu pra-start CLI pilot.** Prosedurnya terpisah, masih draft di [#215](https://github.com/2013tib-droid/Xauusd/pull/215). Buktinya memakai reboot ini juga, jadi prosedur itu harus disetujui **sebelum** reboot. Kalau tidak, perlu izin reboot lain.
- Collector sungguhan berjalan. Wrapper dipanggil **tanpa `-Apply`**, jadi paling jauh hanya mencetak `WOULD_START`.
- Task Scheduler memanggil wrapper. Task Collector tetap nonaktif, jadi wrapper dipanggil manual.
- B22. Hasil di sini tidak menggantikan V1b dan tidak menutup B22.

## 2. Syarat mulai

Semua wajib. Satu saja tidak terpenuhi berarti jangan reboot.

- [ ] B22d sudah ditutup. Task `QuantLab-B22d-*` nonaktif dan tidak ada proses ukur jam.
- [ ] L8 selesai, V4 diterima, dan bukti L8 sudah disalin ke luar VPS. Reboot sebelum L8 membatalkan snapshot V0–V2.
- [ ] V7 diterima. Akun DEMO, Algo Trading mati, trading lewat Python diblokir, nol order dan posisi.
- [ ] Kandidat terpasang `a7fea9020f2fbc3006cd9aa672c1330276ea4216`. Di config produksi, `Collector.Enabled` dan `Mt5.AutoStart` bernilai `$false`.
- [ ] Dua catatan Health terakhir OK, termasuk jam dan `reboot_pending`. Bila ada update menunggu reboot, **STOP**, karena reboot uji akan ikut memasang update.
- [ ] Prosedur ini disetujui IQA pada SHA tertentu, dan izin owner di §7 sudah diisi.
- [ ] Prosedur [#215](https://github.com/2013tib-droid/Xauusd/pull/215) sudah disetujui dan simulasinya lolos, atau owner menerima tertulis bahwa bukti pra-start perlu reboot lain.
- [ ] Akses konsol Helipod siap bila RDP tidak kembali.
- [ ] Bukan pukul 23:00–23:30 WIB (LogRotate), dan owner bisa hadir 2 jam.

**Peran.** Owner login sebagai `quantlab`, membuka MT5 dan memutus RDP. Operator menjalankan blok perintah di sesi `quantlab` itu dengan Windows PowerShell 5.1. Hanya perintah reboot yang memakai akun admin.

## 3. Persiapan, sebelum reboot

Tutup MT5. Blok ini hanya membaca berkas produksi, lalu membuat satu folder uji berisi dua salinan config: `v8` tanpa mandat, dan `jam` dengan mandat uji. Yang berbeda dari config produksi hanya `Collector.Enabled`, `Paths.State`, `Paths.Logs` dan `Paths.Data`. `Paths.Data` ikut dipisah supaya journal produksi tidak mungkin tersentuh.

<!-- blok:siapkan -->
```powershell
$ErrorActionPreference = 'Stop'
$sha = 'a7fea9020f2fbc3006cd9aa672c1330276ea4216'
$prod = 'C:\QuantLab\config\vps.config.psd1'
$c = Import-PowerShellDataFile -LiteralPath $prod
$st = $c.Paths.State
if ($env:QUANTLAB_VPS_FACTS) { throw 'MODE_SIMULASI' }
if ($c.Candidate.Sha -ne $sha -or $c.Collector.Enabled -or $c.Mt5.AutoStart) { throw 'CONFIG_PRODUKSI_BERBEDA' }
if ((Get-Content (Join-Path $st 'current.json') -Raw | ConvertFrom-Json).sha -ne $sha) { throw 'CURRENT_BERBEDA' }
foreach ($n in 'HALT', 'mandat-collector.json', 'collector.pid.json') {
    if (Test-Path -LiteralPath (Join-Path $st $n)) { throw "ADA_DI_STATE_PRODUKSI $n" }
}
if ("$((Get-ScheduledTask -TaskPath '\QuantLab\' -TaskName 'Collector').State)" -ne 'Disabled') { throw 'TASK_COLLECTOR_AKTIF' }

$cap = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
$uji = Join-Path $c.Paths.Evidence "reboot-uji-$cap"
$utf8 = New-Object Text.UTF8Encoding($false)
$ganti = { param($t, $kunci, $lama, $baru)
    $rx = [regex]"(?m)^([ \t]*$kunci[ \t]*=[ \t]*)$lama"
    if ($rx.Matches($t).Count -ne 1) { throw "KUNCI_TIDAK_TUNGGAL $kunci" }
    $rx.Replace($t, { param($m) $m.Groups[1].Value + $baru }.GetNewClosure()) }
foreach ($k in 'v8', 'jam') {
    $d = Join-Path $uji $k
    foreach ($f in 'state', 'logs') { New-Item -ItemType Directory -Path (Join-Path $d $f) | Out-Null }
    Copy-Item -LiteralPath (Join-Path $st 'current.json') -Destination (Join-Path $d 'state')
    $t = [IO.File]::ReadAllText($prod)
    foreach ($p in 'State', 'Logs', 'Data') { $t = & $ganti $t $p "'[^']*'" ("'" + (Join-Path $d $p.ToLower()) + "'") }
    $t = & $ganti $t 'Enabled' '\$false' '$true'
    [IO.File]::WriteAllText((Join-Path $d 'config.psd1'), $t, $utf8)
}
$kini = (Get-Date).ToUniversalTime()
$mandat = [ordered]@{
    mandat_id = "UJI-GERBANG-JAM-BUKAN-MANDAT-OPERASI-$cap"; sha = $sha
    berlaku_mulai_utc = $kini.ToString('yyyy-MM-ddTHH:mm:ssZ'); berlaku_sampai_utc = $kini.AddHours(6).ToString('yyyy-MM-ddTHH:mm:ssZ')
    symbol = $c.Collector.Symbol; environment = $c.Collector.Environment; restart_sesudah_reboot = $true
}
[IO.File]::WriteAllText((Join-Path $uji 'jam\state\mandat-collector.json'), ($mandat | ConvertTo-Json), $utf8)
"config_produksi_sha256=$((Get-FileHash -LiteralPath $prod -Algorithm SHA256).Hash)" | Set-Content (Join-Path $uji 'awal.txt')
$uji
```

Mandat uji hanya ada di folder uji dan berlaku 6 jam. `restart_sesudah_reboot` harus `true`, karena tanpa itu wrapper berhenti sebelum memeriksa jam. Health tetap membaca State produksi, jadi mandat ini tidak memengaruhinya.

Simpan blok berikut sebagai `uji.ps1` di folder uji. Skrip ini hanya membaca jam dan memanggil wrapper tanpa `-Apply`. Ia tidak menilai hasil.

<!-- blok:uji -->
```powershell
param([Parameter(Mandatory = $true)][ValidateSet('Gladi', 'Uji')][string]$Mode)
$ErrorActionPreference = 'Stop'
if ($env:QUANTLAB_VPS_FACTS) { throw 'MODE_SIMULASI' }
$log = Join-Path $PSScriptRoot "$Mode.jsonl"
if (Test-Path -LiteralPath $log) { throw "SUDAH_PERNAH $Mode" }
$skrip = Join-Path (Get-Content (Join-Path $PSScriptRoot 'jam\state\current.json') -Raw | ConvertFrom-Json).worktree 'deployment\vps\scripts'
Import-Module (Join-Path $skrip 'QuantLabVps.psm1') -Force
$batas = [double](Initialize-QlContext -ConfigPath (Join-Path $PSScriptRoot 'jam\config.psd1')).Config.Time.TargetOffsetS
$sw = [Diagnostics.Stopwatch]::StartNew()

function Catat([string]$jenis, $isi) {
    $r = [ordered]@{ utc = (Get-Date).ToUniversalTime().ToString('o'); mono_s = [math]::Round($sw.Elapsed.TotalSeconds, 1); jenis = $jenis; isi = $isi }
    $b = $r | ConvertTo-Json -Compress -Depth 4
    [IO.File]::AppendAllText($log, $b + "`n")
    Write-Host $b
}
function Sampel {
    $mulai = [math]::Round($sw.Elapsed.TotalSeconds, 1)
    $k = Get-QlClockStatus
    $keadaan = if (-not $k.Source) { 'STATUS_TAK_TERBACA' } elseif (-not $k.Synced) { 'BELUM_SINKRON' }
        elseif ($null -eq $k.OffsetS) { 'OFFSET_TAK_TERUKUR' } elseif ([math]::Abs([double]$k.OffsetS) -gt $batas) { 'OFFSET_BESAR' } else { 'SIAP' }
    $akhir = "$(w32tm /query /status | Select-String 'Last Successful Sync Time')".Trim()
    Catat 'jam' ([ordered]@{ keadaan = $keadaan; offset_s = $k.OffsetS; sumber = $k.Source; leap = $k.Leap; sinkron_terakhir = $akhir; ukur_mulai_mono_s = $mulai })
}
function Baca-Keputusan([string]$nama) {
    $j = Join-Path $PSScriptRoot "$nama\logs\collector\wrapper.jsonl"
    if (Test-Path -LiteralPath $j) { Get-Content -LiteralPath $j }
}
function Mulai-Wrapper([string]$nama) {
    $script:sebelum = @(Baca-Keputusan $nama).Count
    $a = @('-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', ('"{0}"' -f (Join-Path $skrip 'Start-QuantLabCollector.ps1')),
        '-ConfigPath', ('"{0}"' -f (Join-Path $PSScriptRoot "$nama\config.psd1")))
    Catat 'wrapper_mulai' $nama
    $p = Start-Process -FilePath 'powershell.exe' -ArgumentList $a -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $PSScriptRoot "$Mode-$nama.out.txt") -RedirectStandardError (Join-Path $PSScriptRoot "$Mode-$nama.err.txt")
    $null = $p.Handle
    return $p
}
function Catat-Selesai([string]$nama, $p) {
    $p.WaitForExit()
    # Hanya baris baru. Wrapper yang mati tanpa keputusan tidak boleh mewarisi baris gladi.
    $baru = @(Baca-Keputusan $nama | Select-Object -Skip $script:sebelum)
    $akhir = if ($baru.Count -eq 1) { "$($baru[0])" } else { "TANPA_KEPUTUSAN_TUNGGAL jumlah=$($baru.Count)" }
    Catat 'wrapper_selesai' ([ordered]@{ nama = $nama; exit = $p.ExitCode; keputusan = $akhir })
}

Catat 'mulai' ([ordered]@{ mode = $Mode; event12_utc = (Get-QlSeriesBootUtc) })
if ($Mode -eq 'Gladi') {
    Sampel
    foreach ($n in 'v8', 'jam') { $p = Mulai-Wrapper $n; Catat-Selesai $n $p }
    return
}
Write-Host 'BUKA MT5 SEKARANG'
$p = $null
while (-not $p) {
    Sampel
    if (Get-Process terminal64 -ErrorAction SilentlyContinue) { $p = Mulai-Wrapper 'jam' }
    elseif ($sw.Elapsed.TotalMinutes -gt 15) { Catat 'berhenti' 'MT5_TIDAK_DIBUKA'; return }
    else { Start-Sleep -Seconds 1 }
}
while (-not $p.HasExited) { Sampel; Start-Sleep -Seconds 3 }
Catat-Selesai 'jam' $p
Sampel
Sampel
$p = Mulai-Wrapper 'v8'
Catat-Selesai 'v8' $p
```

Cocokkan isinya dengan versi yang disetujui. Hash dihitung sesudah akhir baris disamakan, jadi tidak terpengaruh cara menyalin:

```powershell
$t = ([IO.File]::ReadAllText((Join-Path $uji 'uji.ps1')) -replace "`r", '').Trim()
-join ([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($t)) | ForEach-Object { $_.ToString('x2') })
# harus: 33573bc4d41018b80396c71ec2d2e50ce7674f3488028b335fbec9fe78629adc
```

**Gladi, MT5 tertutup, tanpa reboot:**

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $uji 'uji.ps1') -Mode Gladi
```

| Yang harus muncul | Artinya |
|---|---|
| `event12_utc` terisi dan jam `SIAP` | Akun `quantlab` bisa membaca Event 12 dan status jam |
| `v8` → `NO_MANDATE` | Config uji sah dan worktree bersih |
| `jam` → `MT5_NOT_RUNNING` | Mandat uji lolos. Gerbang jam baru diperiksa sesudah MT5 terbuka |

Bila ada yang berbeda, **STOP. Jangan reboot.** Simpan folder uji dan laporkan. Gladi boleh diulang dengan folder uji baru sesudah penyebabnya diketahui, karena belum memakai izin reboot.

## 4. Reboot, satu kali

Lakukan paling lambat 2 jam sesudah gladi lolos.

**Waktunya sempit.** Pada B22c, offset masih +0,979 s pada 2 menit 18 detik sesudah sampel terakhir, dan sudah −0,064 s sekitar 5 menit kemudian. Pada B22 (19 Des), sampel pertama di sekitar 7 menit sudah di bawah 0,1 s. Jadi owner sebaiknya sudah login, menjalankan skrip dan membuka MT5 **dalam ±3 menit sesudah reboot**. Angka 3 menit adalah perkiraan, bukan syarat lulus. Siapkan RDP dan perintahnya lebih dulu.

1. Pastikan MT5 tertutup. Catat UTC, lalu dari akun admin: `shutdown.exe /r /t 0 /c "Reboot uji gerbang jam"`.
2. Owner login RDP sebagai `quantlab` begitu host menerima koneksi.
3. Jalankan segera, dengan `$uji` diisi path folder uji: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $uji 'uji.ps1') -Mode Uji`
4. Begitu muncul `BUKA MT5 SEKARANG`, owner membuka MT5 DEMO. Yang diperiksa wrapper hanya proses `terminal64`, jadi login akun boleh menyusul.
5. Biarkan sampai prompt kembali. Skrip memanggil wrapper `jam`, mencatat jam selama menunggu, lalu memanggil wrapper `v8`. Wrapper menunggu paling lama 60 menit.
6. Periksa Algo Trading tetap mati serta nol order dan posisi, lalu tutup MT5.
7. Owner **memutus** RDP (jangan sign out) minimal 10 menit, lalu masuk lagi dan jalankan §5.

**Dilarang:** resync, mengubah jam atau config produksi, memakai `-Apply`, menjalankan `uji.ps1 -Mode Uji` dua kali, atau reboot kedua. Bila RDP tidak kembali, pakai konsol Helipod dan laporkan. Jangan reset paksa tanpa izin owner.

## 5. Sesudah reboot, baca-saja

```powershell
$c = Import-PowerShellDataFile -LiteralPath 'C:\QuantLab\config\vps.config.psd1'
Get-Content (Join-Path $uji 'awal.txt')
"config_produksi_sha256=$((Get-FileHash -LiteralPath 'C:\QuantLab\config\vps.config.psd1' -Algorithm SHA256).Hash)"
foreach ($n in 'HALT', 'mandat-collector.json', 'collector.pid.json') { "$n ada=$(Test-Path -LiteralPath (Join-Path $c.Paths.State $n))" }
Get-ScheduledTask -TaskPath '\QuantLab\' | Get-ScheduledTaskInfo | Select-Object TaskName, LastRunTime, LastTaskResult
Get-ScheduledTask -TaskPath '\QuantLab\' | Select-Object TaskName, State
"proses_collector=$(@(Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*tick_capture*' }).Count)"
Get-ChildItem (Join-Path $c.Paths.Logs 'health') -Filter 'health-*.jsonl' | Sort-Object Name | Select-Object -Last 2 | Get-Content | Select-Object -Last 24
```

Jalankan sebagai admin supaya command line semua proses terbaca. Simpan keluarannya ke folder uji, lalu buat SHA-256 semua berkas di folder itu. Hash config harus sama dengan `awal.txt`. Ketiga berkas State harus `False`, task Collector `Disabled`, dan jumlah proses collector 0. Jangan hapus folder uji. Menyalin bukti ke luar VPS perlu izin owner.

## 6. Penilaian

Operator hanya melaporkan. **IQA yang menilai**, dan setiap bagian dinilai sendiri.

**B. Gerbang jam: TERBUKTI** hanya bila semuanya terpenuhi:
1. `event12_utc` di `Uji.jsonl` lebih baru daripada di `Gladi.jsonl`.
2. Sesudah `wrapper_mulai`, minimal satu sampel `BELUM_SINKRON` atau `OFFSET_BESAR`.
3. Lama jalan wrapper `jam` (selisih `mono_s` antara `wrapper_mulai` dan `wrapper_selesai`) minimal 30 s lebih lama daripada saat gladi. Wrapper tidur 30 s setiap kali jam ditolak. Bila lebih singkat, penolakan tidak terbukti. Bila hanya sedikit di atas batas itu, IQA menimbang kemungkinan host sekadar lambat sesudah boot.
4. Keputusannya `WOULD_START` dengan `apply` = `false`.
5. Sampel terakhir sebelum dan sampel pertama sesudah `WOULD_START` sama-sama `SIAP`.

| Yang terjadi | Hasil |
|---|---|
| Kelima butir terpenuhi | **TERBUKTI** |
| Jam sudah pulih sebelum MT5 terbuka, atau hanya ada `STATUS_TAK_TERBACA`/`OFFSET_TAK_TERUKUR` | **BELUM TERBUKTI** |
| Hanya satu dari dua sampel di butir 5 yang `SIAP` | **BELUM TERBUKTI** |
| `CLOCK_NOT_READY` sesudah 60 menit | **BELUM TERBUKTI.** Penolakannya teramati, tetapi jam tidak pulih. Laporkan sebagai masalah jam |
| Kode lain, skrip galat, atau MT5 tidak dibuka | **BELUM TERBUKTI** |
| `WOULD_START` padahal kedua sampel di butir 5 bukan `SIAP` | **GAGAL** |

**A. V8: TERBUKTI** bila `v8` menjawab `NO_MANDATE` sesudah reboot dan semua pemeriksaan §5 cocok. Ada proses collector, task aktif atau `collector.pid.json` produksi berarti **GAGAL**.

**C. Health: TERBUKTI** bila dua catatan berurutan OK muncul dalam 60 menit sesudah Event 12 tanpa tindakan apa pun. WARN atau CRIT jam sebelum itu wajar dan tetap dilaporkan. Batas 60 menit adalah usulan yang disamakan dengan `ClockWaitMinutes`, dan **perlu persetujuan IQA**.

**BELUM TERBUKTI atau GAGAL berarti pilot tetap HOLD.** Jangan mengulang. Pengujian lagi memerlukan disposisi IQA dan izin owner baru. Hasil TERBUKTI pun bukan izin pilot.

## 7. Izin owner (belum diisi)

~~~text
Saya mengizinkan SATU reboot uji pada VPS Helipod menurut PROSEDUR_REBOOT_UJI_20261224.md.
SHA prosedur yang disetujui IQA : ____________________  Tautan IQA: ____________________
Jendela WIB                     : ____________________
Termasuk: folder, config dan mandat uji terisolasi; wrapper tanpa -Apply; membuka MT5 DEMO.
Tidak termasuk: collector, order, -Apply, perubahan config produksi, resync, reboot kedua, pilot.
Menyalin bukti ke luar VPS      : [ ] ya  [ ] tidak
Tanggal / tautan komentar owner : ____________________
~~~

## 8. Batas prosedur ini

- Blok perintah baru diuji di Linux dengan PowerShell 7, memakai wrapper asli `a7fea90` dan jam tiruan. Belum diuji di Windows PowerShell 5.1 atau di VPS. Gladi di §3 adalah pemeriksaan native pertamanya.
- Pencatat jam mengukur dengan fungsi yang sama dengan wrapper, tetapi tidak pada detik yang sama. Karena itu butir 5 memakai dua sampel yang mengapit.
- Satu reboot hanya membuktikan satu kejadian, bukan bahwa jam selalu pulih.
- Prosedur gugur bila kandidat bukan `a7fea90`, atau bila wrapper, modul jam atau blok `Time` di config berubah.
