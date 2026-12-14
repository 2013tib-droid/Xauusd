# Panduan Windows untuk mengambil riwayat XAU/USD

**Archived guide for the original WINPREP candidate.** For the remediation branch use the [current Windows owner runbook](PHASE_02B_HDR2_OWNER_RUNBOOK.md).


Gunakan laptop Windows 10/11 x64, folder privat di luar Git dan sinkronisasi cloud, serta sesi demo resmi. Periksa izin pengambilan, penyimpanan, dan pengiriman data untuk entitas broker Anda. Lakukan pemeriksaan perangkat, probe, lalu pilot. Jalankan tahap penuh hanya setelah Anda memeriksa hasil pilot dan menyetujui pengambilan sendiri. Workflow ini hanya membaca riwayat harga.

## 1. Siapkan perangkat

- Pasang Git for Windows dan Python 3.12 x64. Gunakan PowerShell 5.1 bawaan Windows atau PowerShell 7. Jalankan dengan kebijakan yang diizinkan oleh pengelola laptop. [Git](https://git-scm.com/download/win) · [Python](https://www.python.org/downloads/windows/) · [PowerShell](https://learn.microsoft.com/powershell/scripting/install/install-powershell-on-windows)
- Pasang MT5 dari situs XM sesuai entitas Anda. Buka terminal, masuk lewat UI ke akun demo yang diizinkan, periksa status koneksi, nonaktifkan Algo Trading, dan pertahankan larangan trading melalui API Python. Ambil nama server demo dari terminal. Catat nilai **Max bars in chart** sebelum pilot dan pertahankan saat resume. Nilai ini dapat membatasi M1. [XM MT5](https://www.xm.com/mt5) · [Bantuan MT5](https://www.metatrader5.com/en/terminal/help)
- Pasang JForex Desktop dari situs Dukascopy. Masuk secara manual ke demo, tambahkan XAU/USD ke daftar instrumen, periksa bahwa kuotasi aktif, dan atur tampilan waktu UTC. Catat build desktop dan versi API dari klien. Tahap ini mendukung API **2.13.99**. Jika versi berbeda atau tidak dapat diperiksa, hentikan uji JForex dan hubungi QA. Gunakan installer resmi yang cocok dengan perangkat Anda. [Dukascopy platform](https://www.dukascopy.com/swiss/english/forex/jforex/) · [API JForex](https://www.dukascopy.com/wiki/en/development/get-started-api/)
- Siapkan ruang lokal dengan ACL privat. Pastikan Windows Time tersinkron. `w32tm /query /status` dapat gagal jika layanan waktunya tidak aktif. Periksa pengaturan **Date & time** atau minta bantuan administrator sebelum mengandalkan diagnostik jam.

```powershell
git clone --single-branch --branch codex/phase-02b-hdr2-r1-winprep https://github.com/2013tib-droid/Xauusd.git Xauusd-WINPREP
Set-Location Xauusd-WINPREP
git rev-parse HEAD
git status --short
py -3.12 -m venv "$env:LOCALAPPDATA\Hdr2Venv"
$python = "$env:LOCALAPPDATA\Hdr2Venv\Scripts\python.exe"
& $python -m pip install "MetaTrader5==5.0.6231" "numpy==2.5.5"
$root = "$env:LOCALAPPDATA\Hdr2 Private"
New-Item -ItemType Directory -Force -Path $root | Out-Null
icacls $root
w32tm /query /status
$common = @{Python=$python; Root=$root}
```

Bandingkan SHA dengan kandidat yang dilaporkan. Jika memakai JForex saja, Python standar cukup. `-Root` harus menunjuk ke direktori privat yang sudah ada. Path absolut boleh mengandung spasi dan karakter non-ASCII. Nama folder run dan tujuan menggunakan huruf ASCII, angka, garis bawah, atau tanda hubung.

Untuk JForex, isi direktori file strategi lokal di pengaturan desktop dengan nilai `$root`. Pastikan lokasi yang ditampilkan benar sebelum mulai. Unduh JAR referensi dari repositori vendor resmi ke folder privat ini. JAR dipakai untuk pemeriksaan checksum dan tidak dijalankan oleh launcher. [JAR API 2.13.99](https://www.dukascopy.com/client/jforexlib/publicrepo/com/dukascopy/api/JForex-API/2.13.99/JForex-API-2.13.99.jar)

```powershell
$jar = Join-Path $root 'JForex-API-2.13.99.jar'
Invoke-WebRequest -UseBasicParsing -Uri 'https://www.dukascopy.com/client/jforexlib/publicrepo/com/dukascopy/api/JForex-API/2.13.99/JForex-API-2.13.99.jar' -OutFile $jar
(Get-FileHash -LiteralPath $jar -Algorithm SHA256).Hash.ToLowerInvariant()
$jfx = Read-Host 'Path penuh .exe atau shortcut .lnk JForex'
$java = @{JForex=$jfx; ApiJar=$jar}
```

SHA-256 yang diharapkan adalah `bad5923eb37b07aaf3f8f257eec1cfec57d645c1f61ea68ec2b7e179d3736ac2`. Simpan JAR di luar Git. Kompilasi referensi memakai Java 21 dengan target Java 8. Gunakan runtime yang disediakan atau didukung instalasi desktop. Kompilasi lokal dengan JDK bersifat opsional.

## 2. Jalankan preflight tanpa mengunduh riwayat

```powershell
.\scripts\windows\00_preflight.ps1 @common -Provider XM
.\scripts\windows\00_preflight.ps1 @common -Provider JForex @java
$LASTEXITCODE
```

Jika MT5 tidak ditemukan di lokasi umum atau terdeteksi lebih dari satu, gunakan `-Terminal` dengan path penuh `terminal64.exe`. Parameter opsional `-CheckNetwork` menguji TCP 443 situs publik broker. Status `PREPARATION_OK` mencakup versi Windows/PowerShell/Python, waktu UTC, ruang kosong, izin tulis dan SHA kode. Koneksi desktop dan login diperiksa pada tahap berikutnya.

## 3. XM MT5

```powershell
$terminal = Read-Host 'Path penuh terminal64.exe XM'
$server = Read-Host 'Nama server demo XM persis seperti di terminal'
$xm = @{Terminal=$terminal; Server=$server}
.\scripts\windows\01_xm_probe.ps1 @common @xm
$symbol = Read-Host 'Nama simbol XAU/USD persis seperti di Market Watch'
$xm.Symbol = $symbol
.\scripts\windows\01_xm_probe.ps1 @common @xm -Run xm-probe
.\scripts\windows\02_xm_acquire.ps1 @common @xm -Run xm-pilot -Stage Pilot
```

- Perintah pertama membuka jalur baca terminal tanpa mengambil sejarah. Output `SELECT_EXPLICIT_SYMBOL` berisi kandidat. Tampilkan simbol spot XAU/USD yang dipilih dalam **Market Watch**. Konfirmasikan mata uang XAU dan USD serta spesifikasi kontrak nonkedaluwarsa. Jika simbol atau tipe produk meragukan, berhenti dan minta spesifikasi broker.
- Tahap A mengambil lima sampel M1 masing-masing lima menit. Tahap B mengambil lima sampel masing-masing satu jam mulai pukul 14.00 UTC pada tanggal `2020-01-15`, `2020-03-09`, `2023-03-13`, `2026-03-09`, dan `2026-11-30`. Untuk satu pilot, pakai `-Window 2026-11-30` dengan nama run baru. Opsi `-Ticks` menambahkan tick jika diminta. Rentang akhir eksklusif dan tanggal sampel merupakan permintaan ketersediaan.
- `EVIDENCE_REQUIRED` (kode 4) biasanya berarti raw tercatat dengan koordinat waktu sumber atau cakupan belum terbukti. `UNCLASSIFIED_MISSING_DATA` (3) berarti respons kosong/tidak ada data tanpa bukti penutupan. `CAPTURE_FAILED` (2) berarti periksa status SDK, koneksi, akun demo, atau penyimpanan. `COMPLETE` (0) hanya untuk jendela yang memenuhi bukti R1. Laporan per jendela membedakan data kembali, menit tanpa observasi di koordinat sumber, dan cakupan yang belum terverifikasi. Keterbatasan broker yang terdokumentasi perlu bukti bertanggal tersendiri.
- Bila ada bukti resmi mengenai jam atau sesi historis, ikuti skema `evidence.json` pada [runbook R1](PHASE_02B_HDR2_OWNER_RUNBOOK.md). Gunakan `-Evidence` dengan path privat dan nama run baru saat revisi berubah. Jangan mengonversi sendiri timestamp mentah berdasarkan zona waktu laptop.
- Hentikan dengan Ctrl+C. Untuk melanjutkan, ulangi perintah dengan argumen yang identik dan tambahkan `-Resume`. Kode 130 berarti terinterupsi. Simpan seluruh folder run dan folder `-operation`. R1 memeriksa sidik jari dan dapat membaca ulang chunk belum final. Salinan dengan konten sama menggunakan nama hash yang sama. Sidik jari berbeda disimpan terpisah. Respons kosong memiliki batas dua pembacaan per chunk. Jalankan sampel ulang dengan nama run baru jika diperlukan.

Tahap C hanya setelah pilot ditinjau, ruang diperiksa, dan pengambilan penuh disetujui. Perintah berikut meminta 1 Januari 2020 sampai 1 Desember 2026 eksklusif, dalam jendela maksimal enam jam M1 atau satu jam bila `-Ticks` dipilih.

```powershell
.\scripts\windows\02_xm_acquire.ps1 @common @xm -Run xm-full -Stage Full -AuthorizeFull ACQUIRE-2020-01-TO-2026-11
```

## 4. Dukascopy JForex

```powershell
.\scripts\windows\03_jforex_prepare.ps1 @common @java -Run jf-probe -Stage Probe
.\scripts\windows\03_jforex_prepare.ps1 @common @java -Run jf-pilot -Stage Pilot
Get-Content -LiteralPath (Join-Path $root 'jf-pilot-operation\desktop-plan.json')
```

1. Buka file `scripts/JForexHistoryExport.java` di editor strategi lokal JForex. Kompilasi di klien, pertahankan **Full access** nonaktif, dan jalankan strategi lokal di sesi demo dengan instrumen XAU/USD yang aktif. Jangan ubah source Java. Launcher hanya menyiapkan parameter dan tidak membuka desktop atau mengisi login.
2. Untuk setiap entri yang ingin diambil, masukkan `Start UTC`, `End UTC (exclusive)`, `Output folder name within strategy files` dan `Random capture session UUID` dari rencana. Masukkan `DEMO` serta build dan API aktual. Pastikan folder hasil berada langsung di `$root`. Jika klien menyediakan versi paket API, exporter memeriksa kecocokannya. Jika UI meminta akses penuh, batalkan dan minta QA memeriksa instalasi.
3. Mulai probe lima menit dan periksa log lokal, hasil CSV, `session.txt`, `request.txt` dan `.receipt`. Jalankan pilot satu jam hanya setelah memeriksa probe. CSV menyimpan bid, ask, dan volume yang tersedia. Jam tanpa respons tetap belum terklasifikasi.
4. Gunakan **Stop** di JForex sebelum validasi atau resume. Sebelum restart, ulangi perintah prepare yang sama dengan `-Resume`. Gunakan folder dan UUID yang sama hanya selama masih di sesi demo asli. Jika klien restart/reconnect, akun berubah, atau muncul pesan orphan CSV, simpan hasil dan buat run baru. Orphan terjadi bila CSV terbit sebelum receipt final. Melanjutkan langsung dari editor pada folder tersebut dapat menimpa CSV. Jangan hapus atau ubah receipt untuk memaksa resume.
5. Sesudah pilot dan setelah menyetujui pengambilan penuh, gunakan perintah di bawah. Launcher menerbitkan rencana bulanan, strategi membaca dalam segmen per jam. Jalankan satu entri pada satu waktu. Tinjau ruang kosong di Windows sebelum setiap bulan, karena strategi desktop tidak memantau kapasitas disk saat berjalan. Simpan log waktu mulai/selesai privat untuk QA jika diperlukan. Timestamp eksekusi desktop sebetulnya belum tercatat oleh R1.

```powershell
.\scripts\windows\03_jforex_prepare.ps1 @common @java -Run jf-full -Stage Full -AuthorizeFull ACQUIRE-2020-01-TO-2026-11
```

## 5. Ruang dan waktu

Setiap operasi memerlukan minimal 1 GiB ruang bebas. Tahap penuh mensyaratkan cadangan awal 8 GiB untuk XM M1 atau 250 GiB jika ada tick. Ini ambang perencanaan dan dapat tidak cukup untuk feed yang padat. Sekitar 3,64 juta menit kalender mencakup periode target. Dengan asumsi 100–250 byte per row M1, satu salinan padat memerlukan sekitar 0,36–0,91 GB. Untuk tick, satu tick/detik dan 80–180 byte/row memberi sekitar 17–39 GB per salinan jika aliran berjalan terus. Pada sepuluh tick/detik kebutuhan bisa sekitar 175–390 GB. Angka ini berasal dari lebar baris skema CSV dan skenario laju, tanpa pengukuran sesi broker. Replay, beberapa snapshot per chunk dan penyalinan menambah kebutuhan.

Ukur `bytes` dari inventaris dan durasi pilot di laptop Anda. Kalikan median dan maksimum per jam pilot dengan sekitar 60.600 jam kalender sebagai skenario konservatif untuk tick, kemudian tambahkan ruang replay dan snapshot. Untuk waktu, probe/pilot terdiri dari lima permintaan waktu kecil per produk (XM dapat membaca ulang). Sebagai ilustrasi, rata-rata lima detik per jendela memerlukan sekitar 25 detik untuk lima jendela, sekitar 14 jam untuk 10.100 jendela enam jam, atau 84 jam untuk 60.600 jendela satu jam per pembacaan. Login, penundaan SDK, retry, desktop manual dan validasi dapat menambah durasi. Ukur di pilot sebelum memilih full.

## 6. Validasi dan kirim bukti

Saat eksportir sudah berhenti, gunakan nama input tepat seperti yang dibuat launcher. Contoh berikut meninjau satu folder dari tiap pilot. Ulangi untuk folder yang ingin dikirim. `-Destination` harus baru. Paket mengulang pemeriksaan langsung dari input sehingga laporan lama tidak terbawa.

```powershell
.\scripts\windows\04_validate_exports.ps1 @common -Source mt5 -InputFolder xm-pilot-20261130 -Destination review-xm-nov
.\scripts\windows\04_validate_exports.ps1 @common -Source jforex -InputFolder jf-pilot-20261130 -Destination review-jf-nov
.\scripts\windows\05_package_evidence.ps1 @common -Source mt5 -InputFolder xm-pilot-20261130 -Destination qa-xm-nov
Get-FileHash -LiteralPath (Join-Path $root 'qa-xm-nov\evidence.zip') -Algorithm SHA256
```

Paket berisi manifest, cakupan, checksum, status eksekusi, inventaris dan ringkasan validasi. Kode 4 dengan `REVIEW_REQUIRED` masih dapat menghasilkan ZIP. Kode 2 mengindikasikan kegagalan operasional, termasuk checksum/receipt tidak cocok. Gunakan tujuan baru setelah perbaikan dan pertahankan bukti lama. Diagnostik meninjau urutan, duplikat, harga/bid/ask/OHLC, lonjakan kandidat (>5% antarbaris dalam chunk), interval kosong dan batas permintaan. Tick berbeda pada milidetik yang sama dapat sah. Gap kandidat tidak otomatis berarti pasar tutup. Diagnostik dan integritas belum menetapkan kelayakan provider.

Buka ZIP secara lokal sebelum mengirim. Pastikan server/simbol dan versi yang diproyeksikan boleh dibagikan. Jangan kirim kata sandi, token, nomor akun, foto layar akun, konfigurasi terminal, data mentah, atau artefak sumber privat. Kirim `evidence.zip` dan checksum melalui kanal privat yang disepakati QA. Untuk raw, bila QA membutuhkannya dan persyaratan broker membolehkan, salin file yang tercantum dalam `raw-inventory.json` ke arsip terpisah di penyimpanan privat dan cocokkan hash. Jangan sertakan cache atau profil terminal. Jangan commit atau upload raw ke GitHub. Seluruh transfer dilakukan pemilik.
