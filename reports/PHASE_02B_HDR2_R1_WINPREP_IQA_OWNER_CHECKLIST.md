# Checklist pemilik Windows

**Probe koneksi XM tanpa riwayat: GO BERSYARAT. Pilot riwayat: NO-GO.** Pemeriksaan koneksi Dukascopy terbatas pada login demo dan kuotasi di UI resmi. Tunda probe yang mengambil riwayat, pilot kedua penyedia, dan tahap penuh sampai QA menutup temuan yang menghalangi. Status koneksi dan kelayakan data kedua provider masih belum terverifikasi.

## Siapkan perangkat dan checkout

- Gunakan Windows 10/11 x64 dan PowerShell 5.1 atau 7 yang diizinkan administrator. Pasang Git dan Python 3.12 x64. Pastikan Windows Time tersinkron melalui **Settings → Time & language → Date & time** atau `w32tm /query /status`. [Git](https://git-scm.com/download/win) · [Python](https://www.python.org/downloads/windows/) · [PowerShell](https://learn.microsoft.com/powershell/scripting/install/install-powershell-on-windows)
- Buat penyimpanan lokal privat di luar Git, folder sinkronisasi, dan profil terminal. Periksa ACL dengan `icacls`, izin broker atas akses serta penyimpanan data, dan minimal 1 GiB ruang bebas. Jangan melemahkan kebijakan PowerShell. Jika skrip diblokir, minta administrator menyetujui cara eksekusinya.
- Pasang MT5 resmi XM untuk entitas broker Anda. Buka terminal dan masuk lewat UI ke akun demo, cek koneksi, matikan **Algo Trading**, biarkan perdagangan melalui API Python diblokir, lalu catat nama server serta nilai **Max bars in chart**. [MT5 XM](https://www.xm.com/mt5)
- Untuk Dukascopy, pasang JForex Desktop resmi, masuk ke demo lewat UI, tambah **XAU/USD**, periksa kuotasi, atur tampilan waktu UTC, dan catat build serta versi API. Untuk persiapan JForex, pastikan API 2.13.99 dapat dikonfirmasi dan **Full access** tetap nonaktif. Arahkan direktori berkas strategi ke root privat. [JForex](https://www.dukascopy.com/swiss/english/forex/jforex/) · [API](https://www.dukascopy.com/wiki/en/development/get-started-api/)

```powershell
git clone --single-branch --branch codex/phase-02b-hdr2-r1-winprep https://github.com/2013tib-droid/Xauusd.git Xauusd-WINPREP
Set-Location Xauusd-WINPREP
git switch --detach 726a239400f540392a91b4b5b07ccae6987df2db
git rev-parse HEAD
git status --short
py -3.12 -m venv "$env:LOCALAPPDATA\Hdr2Venv"
$python = "$env:LOCALAPPDATA\Hdr2Venv\Scripts\python.exe"
& $python -c "import struct,sys; assert sys.version_info[:2] == (3,12) and struct.calcsize('P') == 8"
& $python -m pip install "MetaTrader5==5.0.6231" "numpy==2.5.5"
$root = "$env:LOCALAPPDATA\Hdr2 Private"
New-Item -ItemType Directory -Force -Path $root | Out-Null
icacls $root
$common = @{Python=$python; Root=$root}
```

Hentikan bila SHA berbeda, Git menunjukkan perubahan, atau perintah persiapan gagal. Instalasi paket MT5 dan NumPy hanya diperlukan untuk XM.

## Periksa koneksi tanpa meminta riwayat

```powershell
$terminal = Read-Host 'Path absolut terminal64.exe XM'
$server = Read-Host 'Nama server demo persis seperti di MT5'
$xm = @{Terminal=$terminal; Server=$server}
.\scripts\windows\00_preflight.ps1 @common -Provider XM -Terminal $terminal
$LASTEXITCODE
```

Harapkan `PREPARATION_OK` dan kode 0. Jika gagal, periksa Python yang dipilih, paket, path terminal, kapasitas, dan izin tulis. `-CheckNetwork` hanya menguji TCP situs publik. Setelah preflight berhasil, jalankan:

```powershell
.\scripts\windows\01_xm_probe.ps1 @common @xm
$LASTEXITCODE
```

`SELECT_EXPLICIT_SYMBOL` dengan kode 2 berarti terminal demo mengembalikan daftar kandidat. Berhenti di sini. Catat simbol spot XAU/USD yang terlihat, cek mata uang dan spesifikasi nonkedaluwarsa di **Market Watch**, dan laporkan kandidat yang ambigu ke QA. `DISCONNECTED` atau `AUTH_FAILURE` memerlukan pemeriksaan terminal dan login demo.

Untuk memeriksa prasyarat lokal JForex, unduh JAR resmi ke root privat. Cocokkan SHA-256 dengan `bad5923eb37b07aaf3f8f257eec1cfec57d645c1f61ea68ec2b7e179d3736ac2`. Setelah cocok, jalankan `00_preflight.ps1 @common -Provider JForex -JForex $jfx -ApiJar $jar` dengan path absolut dan cek kode 0. Keberhasilan preflight dan kuotasi UI masih belum menguji API histori. [JAR resmi](https://www.dukascopy.com/client/jforexlib/publicrepo/com/dukascopy/api/JForex-API/2.13.99/JForex-API-2.13.99.jar)

## Setelah QA membuka kembali tahap riwayat

- Gunakan hanya revisi yang disetujui QA. Mulai dari satu jendela, misalnya `2026-11-30` pukul 14.00 UTC. Pada kandidat ini, probe XM dengan `-Symbol` dan `-Run` meminta lima jendela lima menit. `02_xm_acquire.ps1 -Stage Pilot -Window 2026-11-30` membatasi permintaan ke satu jam; `-Evidence` terdapat di launcher akuisisi. Gunakan nama run baru, opsi M1 bawaan, dan tambahkan tick hanya bila QA memintanya. Untuk JForex cocokkan setiap batas, folder, UUID dan sesi demo dengan permintaan QA sebelum menjalankan strategi lokal.
- Hentikan XM dengan Ctrl+C dan JForex dengan **Stop**. Simpan raw, receipt, staging, dan folder operasi tanpa diedit. Jangan mulai ulang JForex dari editor sebelum prepare `-Resume` berhasil dan QA menyetujui pengaturan. Jika ada orphan, sesi berubah, atau inisialisasi parsial ditolak, pertahankan folder lengkap dan gunakan run baru setelah QA meninjau. Periksa ruang disk sebelum melanjutkan.
- Saat eksportir berhenti, `04_validate_exports.ps1` dan `05_package_evidence.ps1` menerima `@common -Source mt5|jforex -InputFolder <folder> -Destination <nama-baru>`. Pilih satu nilai nyata untuk `-Source`. Tinjau manifest, status interval, inventaris, dan SHA-256 ZIP serta berkas di dalamnya. Periksa ZIP secara lokal sebelum berbagi. Respons kosong atau cakupan parsial perlu bukti terpisah untuk menyimpulkan jam pasar.
- Jangan bagikan nomor akun, token, kata sandi, konfigurasi terminal, tangkapan layar akun, atau raw melalui GitHub. Setelah izin broker dan kanal privat disepakati, bagikan ZIP metadata dan checksum secara manual. Tahap penuh memerlukan persetujuan eksplisit terpisah serta `-AuthorizeFull ACQUIRE-2020-01-TO-2026-11` pada antarmuka WinPrep. Persetujuan tersebut belum diberikan.
