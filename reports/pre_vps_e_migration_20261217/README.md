# Pre-VPS E · Kesiapan migrasi laptop native ke VPS (17 Desember 2026)

Pelaksana: Claude Laptop (Opus 5.5) di laptop owner (ASUS X412FL, Windows 11 Home 26300), Wi-Fi profil Public.
Basis `origin/main` `4bf945b` (#124) sesudah fetch, 0 PR terbuka saat mulai dan saat menulis. Branch
`sprint/pre-vps-e-migration` dikerjakan di worktree terpisah. Checkout bersama owner
(`claude/oa-nat-01-provision-root`, bersih) tidak disentuh.

Laporan ini **tidak** mengubah Master Log, `web/progres.html` atau matriks blocker. Pencatatan diserahkan ke
Paket D (§9).

**Tidak dijalankan:** L8, Drive lane A/B/C, perintah `drive_diagnostic` apa pun (termasuk `inspect`), MT5,
collector, backtest, trading, pilot, akuisisi atau transfer data, akses holdout, upload, penghapusan berkas,
perubahan pengaturan keamanan, `w32tm /resync` atau `/config`, perubahan service atau registry. Isi store OAuth,
konfigurasi MT5, berkas pasar dan berkas akun **tidak dibuka**. Yang dibaca hanya nama, ukuran dan waktu ubah.

| Dokumen | Isi |
|---|---|
| README ini | inventaris, klasifikasi, manifest, jam, temuan, keputusan owner, serah ke Paket D |
| [PROSEDUR_MIGRASI.md](PROSEDUR_MIGRASI.md) | migrasi MT5, Python, konfigurasi collector, Google Drive, transfer bukti ber-manifest |
| [OAUTH_GRANT_VPS.md](OAUTH_GRANT_VPS.md) | grant OAuth baru di VPS tanpa menyalin token |
| [CHECKLIST_PEMINDAHAN.md](CHECKLIST_PEMINDAHAN.md) | checklist laptop → VPS, urut dan berbukti |
| [bukti/](bukti/) | pembacaan jam, ringkasan manifest, perbandingan dependensi (tersamar, LF) |

## 1. Ringkasan

- **Migrasi = bangun ulang, bukan salin.** VPS sudah bisa dibangun utuh dari GitHub (SHA terpatok), lock
  dependensi, installer resmi, login yang diketik owner dan grant OAuth baru ([#118](../DELIVERY_C_VPS_20261216.md),
  #121). Tidak ada berkas laptop yang *wajib* dipindah.
- **Yang boleh dipindah hanya bukti mentah**, dan itu pun opsional dengan mandat owner: 280 berkas, 9.539.476
  byte, manifest SHA-256 `9ad2f9d4…` (§5). Rahasia, data broker atau akun, data pasar, venv, worktree dan basetemp
  pytest tidak ikut.
- **Jangan dipindah:** 4 store OAuth (`client.oauth.json` dan `state.dpapi` masing-masing), konfigurasi MT5
  (`accounts.dat`, `common.ini`, `servers.dat`), `bases` MT5 (tick GOLD sejak 2022-01, history GOLD 2016–2026,
  ±1,8 GiB, rentangnya mencakup tanggal holdout), `data/*.csv`, EA lama di instalasi XM.
- **Jam:** laptop membeku lagi selama mati, +117.996 s (±32,8 jam). W32Time mengoreksi otomatis ±2 menit sesudah
  menyala, lalu sinkron NTP ±4 menit kemudian. Offset 7–15 menit sesudah sinkron masih 0,15–0,74 s. **B22 tetap
  FAIL**, sesuai 15 Des (§6).
- **Temuan baru terpenting: MIG-E-01.** Lock VPS tidak memuat `requirements-low-storage-backup.txt`.
  `cryptography` di lock 51.0.1 sedangkan pin repo 50.0.0, dan `PyNaCl` tidak ada. Akibatnya `backup.py` (jalur B7)
  tidak bisa diimpor di VPS, dan V5 di VPS akan berjalan dengan set dependensi yang berbeda dari Drive A/B/C laptop
  (§7).
- **Tidak ada blocker yang tertutup.** Hitungan 13/17 dan NO-GO tidak berubah.

## 2. Sumber yang dipakai (tidak diulang)

| Sumber | Yang diambil |
|---|---|
| [Native 15 Des](../native_delivery_20261215/README.md) (v1.79, #116) | lane A/B/C PASS (tidak diulang), L8 FAIL (tidak diulang), B22 FAIL, CLK-BOOT-01, WIN-PIN-01, daftar bukti mentah |
| [Paket C VPS](../DELIVERY_C_VPS_20261216.md) (#118) dan finalisasi #121 (`3e4c24e`) | `deployment/vps/`: runbook instalasi, OAUTH_RESTORE, checklist V0–V8, lock, skrip manifest |
| [Transisi VPS v1.74 §8](../XAUUSD_NATIVE_ACCELERATION_VPS_TRANSITION_20261214.md) | inventaris dependensi dan komponen tak portabel |
| [Runbook OAuth owner](../XAUUSD_GOOGLE_DRIVE_OAUTH_OWNER_RUNBOOK.md) | blok ACL folder privat, keluaran `authorize`/`inspect`, kode keluar |

## 3. Inventaris laptop (butir 1)

Diukur 17 Des 08:33–08:45 WIB. Path ditulis dengan variabel lingkungan. Nomor akun broker diganti `<akun-A>`/`<akun-B>`.

### 3.1 Data dan berkas lokal

| Lokasi | Ukuran | Berkas | Isi |
|---|---|---|---|
| `%LOCALAPPDATA%\QuantLab` | 3,72 GiB | 81.245 | 18 worktree git (15–346 MiB, empat dengan `.venv` 3.12.10 ±327 MiB), `venv313-dciqa-diag` 146 MiB, basetemp pytest (`wnat-tmp-*`, `pytest-oanat03-*`, `drive-tmp-*`, `l8-tmp-*`, `diag-tmp-*`) ±1,6 GiB, empat folder `restore-*` @ 25 MiB, `evidence-native-20261215` (1 berkas jam) |
| `%LOCALAPPDATA%\XAUUSD QuantLab` | 0,24 GiB | 8.654 | store `DriveOAuth`, `DriveOAuth-OA-NAT-03-a/b/c` (masing-masing `client.oauth.json` 404 B, `state.dpapi` ±3,2 KB, `installation.locked/guard`, penunjuk objek sintetis `*.archive.json`/`*.published.json`, fixture sintetis 25 MiB), worktree `DriveOAuth-main060ab84` dan `DriveOAuth-review` dengan venv. ACL `DriveOAuth`: tanpa pewarisan, satu ACE pemilik |
| `%USERPROFILE%\xauusd_evidence` | 1,92 GiB | 811 | bukti mentah 9–15 Des. 1,92 GiB di antaranya basetemp pytest (`pytest-fin-c`, `bt-*`, 501 berkas) |
| `%USERPROFILE%\QuantLab\Xauusd` | 0,30 GiB | 9.828 | clone pilot `060ab84` dan `.venv` (satu-satunya venv dengan `MetaTrader5`) |
| Checkout bersama `Documents\COWORK OS\XAUUSD` | 0,36 GiB | 9.339 | branch `claude/oa-nat-01-provision-root`, `.venv`, `data/` berisi 3 CSV pasar (75,9 MiB, rentang tidak dibaca) dan 3 keluaran `cekdata` |
| `%APPDATA%\MetaQuotes\Terminal\<hash-1>` (origin `Program Files\MetaTrader 5`) | 2,21 GiB | 1.573 | `bases\XMGlobal-MT5 2`: tick GOLD 61 berkas 1.337 MiB (`202201.tkc` … `ticks.dat`), history GOLD 15 berkas 438 MiB (`2016.hcc`–`2026.hcc`), history FX; `config\` (`accounts.dat`, `common.ini`, `servers.dat`, `terminal.ini`); `trades\<akun-A>` |
| `%APPDATA%\MetaQuotes\Terminal\<hash-2>` (origin `Program Files\XM Global MT5`) | 0,50 GiB | 1.563 | `bases` server MT5 2/12/15 (history GOLD 2023–2026), `trades\<akun-A>` dan `trades\<akun-B>`, `MQL5\Experts` memuat satu EA non-bawaan (`RangeBreakoutEA v2`) |
| `%APPDATA%\MetaQuotes` lain | 0,82 GiB | — | `WebInstall` 414 MiB, `Terminal\Community` 408 MiB, `Tester` 17 MiB |
| `Program Files\MetaTrader 5` / `XM Global MT5` | 0,33 / 0,29 GiB | — | `terminal64.exe` build 6380 / 6230, keduanya bertanda tangan `MetaQuotes Ltd.` (Valid) |

Tidak ditemukan: konfigurasi collector, tugas terjadwal QuantLab/XAUUSD/MetaTrader (0), journal collector nyata
(semua `.db`/`.sqlite*` berada di basetemp pytest), Google Drive desktop (tidak terpasang; Drive hanya lewat API
`drive.file`). MT5 tidak berjalan saat inventaris.

### 3.2 Dependensi dan host

| Komponen | Laptop (diukur) | Catatan VPS |
|---|---|---|
| OS / CPU / RAM | Windows 11 Home 26300; i7-8565U 4C/8T; 7,85 GiB (bebas 1,85 GiB dengan VS Code dan Claude terbuka) | Server 2022/2025, ≥ 4 vCPU non-burstable, ≥ 8 GB |
| Disk | C: NTFS 475,4 GB, bebas 159,6 GB | C: ≥ 40 GiB bebas, D: ≥ 100 GiB |
| Python | 3.12.10 dan 3.13.2 per-user (`py` launcher); 10 venv (9× 3.12.10, 1× 3.13.2) | 3.12.10 dari NuGet PSF terpatok (S10) |
| Paket | venv kandidat `final-963f084`: 43 paket; venv pilot: 30 paket + `MetaTrader5` 5.0.6231 | lock 43 paket; selisih di §7 MIG-E-01 |
| Git / Node / PowerShell | git 2.56.0.windows.4, Node 22.23.4, PS 5.1.26100, `pwsh` tidak ada | git ≥ 2.45, `core.autocrlf=false`; Node tidak perlu; PS 5.1 |
| MT5 | dua instalasi (build 6380 generik, build 6230 XM) | satu instalasi portable baru |
| Jam | W32Time Automatic (Delayed), Fast Startup aktif, baterai 0% | lihat §6 |

### 3.3 Kebutuhan storage

| Arah | Ukuran | Dasar |
|---|---|---|
| Jejak proyek di laptop | ±10,7 GiB | jumlah §3.1 |
| Laptop → VPS (bukti ber-manifest, opsional) | 9,1 MiB | §5 |
| Dibangun ulang di VPS | ±3 GB per SHA (Python, venv, worktree) + MT5 0,3 GB + data dir 2,3–2,8 GB | INSTALL_RUNBOOK §10 (v1.75) |
| Data pasar di VPS (bila dimandatkan) | acuan laptop: GOLD ±1,8 GiB di `bases` | diunduh terminal VPS atau lewat `ekspor-dev` (#122) dengan mandat, bukan disalin |
| Staging collector | 93,7 GiB / 30 hari | model Paket 3/7, INSTALL_RUNBOOK §10 |

Kebutuhan VPS tidak berubah dari #118/#121. Bandwidth migrasi dari laptop dapat diabaikan.

## 4. Klasifikasi: dipindah atau tidak (butir 2)

| Kelas | Arti | Isi |
|---|---|---|
| **M** pindah dengan manifest | boleh disalin ke VPS atau arsip owner, hanya dengan mandat transfer | 280 berkas bukti mentah di `xauusd_evidence` + 1 berkas jam `evidence-native-20261215` (§5) |
| **B** bangun ulang | dibuat baru di VPS dari sumber resmi | Python, venv, worktree, MT5 (instalasi + data dir), config `vps.config.psd1` dari template, tugas terjadwal, store OAuth (lewat `authorize`) |
| **J** jangan dipindah | rahasia atau terikat user/mesin | `client.oauth.json` dan `state.dpapi` (4 store), `installation.locked/guard`, `*.archive.json`/`*.published.json` (ID Drive privat), `config\accounts.dat`, `common.ini`, `servers.dat`, `terminal.ini`, `trades\<akun>`, login MT5 |
| **K** keputusan owner | data broker/akun atau isi pasar, tidak masuk set migrasi default | 25 berkas bukti (`akun_netting_20261209`, `mt5spec_20261211`, `owner_20261210\mt5\`, `xm_account_type_confirmation.txt`, `mt5_export_console.txt`, `cekdata_*`, `native-vps-20261214\mt5_probe_*`, `b19\*.png`, `akuisisi_bar_20261209`); `bases` MT5; `data/*.csv`; EA `RangeBreakoutEA v2` |
| **T** tetap di laptop | tidak dipindah, tidak dihapus | lane `DriveOAuth-OA-NAT-03-a/b/c` dan folder `restore-*` (keputusan 15 Des), basetemp pytest (2,06 GB di bukti, ±1,6 GiB di `QuantLab`), worktree lama, instalasi MT5 laptop |

Data pasar (K) tidak disalin mentah karena rentangnya mencakup tanggal holdout (HIST-EXP-01: 2026-03-09,
2026-11-30). Akuisisi di VPS harus lewat pipeline yang menegakkan batas holdout di kode (#122) dengan mandat
tersendiri. Inventaris ini hanya membaca nama dan ukuran berkas.

## 5. Manifest lokal (butir 3)

Lokasi: `%LOCALAPPDATA%\QuantLab\migrasi-pre-vps-e-20261217\` (di luar repo dan di luar root yang di-hash).

| Berkas | Entri | Byte | SHA-256 berkas manifest |
|---|---|---|---|
| `xauusd_evidence.SHA256SUMS` | 280 | 9.539.476 | `9ad2f9d4f57115d913edf9eb7a575bcc820b23f219557e675764f52509a05fab` |
| `evidence-native-20261215.SHA256SUMS` | 1 | 8.404 | `c4bfbfc806c6a023e347d7bfbc2d84f0ab95f0d3e3a50c9b4b688f8220950edb` |
| `xauusd_evidence.DIKECUALIKAN.tsv` (daftar pengecualian, path + ukuran) | 531 | — | `30f9c872c5a55ecfb469b3b6337ed8a52c21ed87ef21257ad92b9e2ab8ea8f06` |

Juga di folder itu (tidak masuk manifest): `pip freeze` venv kandidat dan venv pilot.

- **Format** sama dengan `New-QuantLabManifest.ps1`: `<hex>  <path>`, urut ordinal, LF, UTF-8 tanpa BOM.
  Skrip deployment itu tidak bisa mengecualikan subfolder, jadi dipakai skrip setara dengan allow-list
  (MIG-E-05).
- **Dikecualikan:** RAHASIA 5 (pola `*.dpapi`/`client*.json`, semuanya fixture tes di basetemp `bt-pwsh51`),
  BASETEMP 501 (2.056.390.456 byte), KEPUTUSAN_OWNER 25 (136.828 byte).
- **Verifikasi read-only** dengan `deployment/vps/scripts/Test-QuantLabManifest.ps1`:
  `RESTORE_MANIFEST_VERIFIED files=280 extra=531` (dengan `-AllowExtra`, karena berkas yang dikecualikan tetap di
  sumber) dan `RESTORE_MANIFEST_VERIFIED files=1 extra=0`. Keduanya exit 0.
- Hash manifest dicatat di laporan ini sebagai kanal terpisah dari data (OAUTH_RESTORE §3.1). Di tujuan,
  verifikasi memakai `-ExpectedManifestSha256` tanpa `-AllowExtra` ([PROSEDUR_MIGRASI §5](PROSEDUR_MIGRASI.md)).
- Manifest dibuat saat jam laptop berselisih ±0,4–0,7 s, sesudah sinkron. Isi manifest tidak bergantung jam.

Rincian per folder: [`bukti/manifest_ringkasan.txt`](bukti/manifest_ringkasan.txt).

## 6. Jam Windows, read-only (butir 6)

Tidak ada perubahan. Pembacaan: `w32tm /query /status|/peers`, `/stripchart`, registry W32Time, event log.
Bukti: [`bukti/jam_20261217_baca.txt`](bukti/jam_20261217_baca.txt).

| Pengamatan | Nilai |
|---|---|
| Layanan | W32Time Running, Automatic (Delayed Start), sama dengan keputusan 14 Des |
| Konfigurasi | `Type=NTP`, `time.windows.com,0x8 pool.ntp.org,0x8`, Max Pos/Neg PhaseCorrection 54.000, SpecialPollInterval 32.768, ResolvePeerBackoff 15 menit × 7, `UtilizeSslTimeData=1`; sama dengan 15 Des |
| Daya | Fast Startup aktif (`HiberbootEnabled=1`), baterai 0%. Boot terakhir 15 Des 23:36:57 WIB |
| Jam membeku | 17 Des 08:25:48 WIB: dari 15 Des 23:39:12 WIB ke waktu benar, **+117.996 s**, oleh W32Time (event 52 dan 261), ±2 menit sesudah menyala |
| Lompatan 3 hari terakhir | 14 Des +204.226 s · 15 Des +77.937 s · 17 Des +117.996 s, ketiganya sesudah laptop mati |
| Sinkron NTP | peer tak terjangkau sampai 08:26:22 (event 47), sinkron `pool.ntp.org` 08:29:40 (event 35/37). Jedanya ±4 menit sesudah lompatan, lebih cepat dari 15 Des (±17 menit) |
| Offset `stripchart` | 08:36–08:37: +0,68…+0,74 s (10 sampel, 2 server). 08:41: +0,39/+0,40 (pool), +0,62 (time.windows.com). 08:43–08:44: +0,63, +0,61, +0,15 (pool), +0,50 (time.windows.com). Banyak sampel timeout `0x800705B4` |
| HTTP `Date` | selisih 0,65 s (resolusi 1 s) |
| Status | Stratum 3, Root Dispersion 8,61 s, poll 1.024 s. VMICTimeProvider berhenti (wajar di non-VM) |

**Verdict: B22 tetap FAIL** (|offset| > 0,1 s 7–15 menit sesudah sinkron; lompatan beku terulang). Tanda offset
hari ini positif, sedangkan 15 Des tercatat negatif (−0,62…−0,65 s). Arah dan penyebabnya tidak disimpulkan
dari sampel ini. Lompatan +117.996 s melampaui MaxPosPhaseCorrection 54.000 s dan terjadi sebelum ada peer NTP.
Ini konsisten dengan Secure Time Seeding (`UtilizeSslTimeData=1`), tetapi belum dibuktikan.

Implikasi migrasi: cap waktu yang dibuat laptop beberapa menit pertama sesudah menyala bisa salah sampai beberapa
hari. Pembuatan bukti, manifest dan transfer dari laptop harus menunggu sinkron (event 35). Masalah RTC laptop
tidak terbawa ke VPS, tetapi V1b tetap harus dibuktikan di VPS.

## 7. Temuan

| ID | Tingkat | Isi | Pemilik |
|---|---|---|---|
| **MIG-E-01** | MEDIUM | Lock `requirements-vps-win-py312.lock.txt` disusun dari data + realtime + drive-oauth saja. `requirements-low-storage-backup.txt` (`cryptography==50.0.0`, `PyNaCl==1.6.2`) tidak tercakup. Lock memuat `cryptography 51.0.1`, bertentangan dengan pin repo, dan tidak memuat `PyNaCl`, sehingga `scripts/low_storage/backup.py` (`from nacl.bindings …`, jalur B7/V6) gagal impor di VPS. Venv kandidat tempat Drive A/B/C lulus memakai `cryptography 50.0.0`, `google-auth 2.63.6`, `PyNaCl 1.6.2`. Lock memakai 51.0.1, 2.63.5 dan tanpa PyNaCl. Komentar lock menyebut 2.63.5 "terukur di laptop" (v1.74), padahal venv 15 Des memakai 2.63.6. Tes `test_lock_python_terpatok_dan_ber_hash` tidak memeriksa berkas low-storage-backup. [Bukti](bukti/dependensi_laptop_vs_lock_vps.txt) | engineering deployment (pemilik #118/#121) + review |
| MIG-E-02 | MEDIUM | CLK-BOOT-01 berlanjut: jam membeku untuk ketiga kalinya dalam 3 hari. Koreksi otomatis bekerja, tetapi offset 0,15–0,74 s bertahan ≥ 15 menit sesudah sinkron. Tidak ada perubahan pengaturan (butuh izin tertulis) | owner + engineering |
| MIG-E-03 | LOW | Dua instalasi MT5 dan dua data dir dengan folder akun `<akun-A>`/`<akun-B>`, plus EA non-bawaan di instalasi XM. Tidak ada yang dipindah. VPS memakai satu instalasi portable baru dengan Algo Trading OFF. Nasib instalasi laptop adalah keputusan owner (tidak dihapus) | owner |
| MIG-E-04 | INFO, terbuka | V6 (restore lintas mesin): instalasi Drive VPS membuat root privat sendiri. Belum diverifikasi apakah grant VPS (klien baru, proyek sama, cakupan `drive.file`) bisa membaca objek yang dibuat instalasi laptop, atau apakah `drive_diagnostic restore` bisa memakai root instalasi lain. Perlu dijawab sebelum merencanakan V6 | engineering + IQA |
| MIG-E-05 | LOW | `New-QuantLabManifest.ps1` meng-hash seluruh root tanpa opsi pengecualian. Untuk `xauusd_evidence`, itu berarti 2,06 GB basetemp (termasuk fixture tes bernama `client.oauth.json`/`state.dpapi`, yang tetap tersaring pola rahasia). Usulan: parameter `-Exclude` + tes | engineering deployment |
| MIG-E-06 | INFO | Grant OAuth asli laptop (mode Testing) diperkirakan kedaluwarsa ±17 Des (v1.79). Tidak diperiksa karena perlu perintah Drive. Bila laptop tidak lagi dipakai untuk Drive, owner boleh membiarkannya kedaluwarsa. Reauthorize hanya dengan keputusan | owner |
| MIG-E-07 | INFO | Data pasar laptop (MT5 `bases`, `data/*.csv`) tidak boleh menjadi jalur migrasi data riset. Rentangnya mencakup tanggal holdout, dan isinya belum dibuka | owner (mandat data) |

## 8. Keputusan owner yang dibutuhkan

1. Mandat transfer bukti kelas M (opsional): tujuan (VPS atau arsip), kanal, dan siapa yang menyalin.
2. Status 25 berkas kelas K: tetap di laptop (default), atau ikut set migrasi sesudah ditinjau owner.
3. Sumber `client.oauth.json` di VPS: (a) unduh ulang klien yang sama, (b) klien Desktop baru khusus VPS di proyek
   yang sama (disarankan OAUTH_RESTORE), atau (c) tanpa Drive.
4. Grant laptop: biarkan kedaluwarsa, atau reauthorize karena laptop tetap menjadi cadangan (MIG-E-06).
5. Penanganan MIG-E-01 sebelum S13 di VPS (lock dibuat ulang dan direview).
6. Instalasi MT5 laptop dan EA lama (MIG-E-03): dibiarkan (default).
7. Keputusan yang sudah terbuka tetap berlaku: sewa VPS (#118 §12), CLK-BOOT-01/B22, izin L8 baru, N-C9 dan B7.

## 9. Serah ke Paket D

Paket D sebagai penulis log dapat mencatat:

- Pre-VPS E: branch `sprint/pre-vps-e-migration`, basis `4bf945b`. Isinya laporan dan prosedur saja, tanpa kode.
- Inventaris laptop dan klasifikasi M/B/J/K/T. Manifest lokal 280 + 1 entri (`9ad2f9d4…`, `c4bfbfc8…`), verifikasi
  read-only exit 0. Tidak ada transfer.
- Jam 17 Des: lompatan beku +117.996 s, sinkron otomatis ±4 menit, offset 0,15–0,74 s. **B22 tetap FAIL.**
- Temuan MIG-E-01 (MEDIUM, lock vs `requirements-low-storage-backup.txt`) dan MIG-E-02…07.
- **Tidak ada blocker yang tertutup**: Fase 6 tetap 13/17, NO-GO. L8 dan Drive A/B/C tidak diulang.
- Penulis laporan ini sama dengan pelaksana inventaris. Review independen dibutuhkan sebelum prosedur dipakai.

## 10. Bukti

[`bukti/`](bukti/) memuat 3 berkas tersamar (tanpa nama user, host, SSID, nomor akun atau email), LF, dengan
`.gitattributes` `* -text`. Hash ada di [`bukti/SHA256SUMS.txt`](bukti/SHA256SUMS.txt). Manifest penuh, daftar
pengecualian dan `pip freeze` mentah tetap di laptop (§5).
