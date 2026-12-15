# XAUUSD QuantLab — Native Acceleration Round 2 (14 Des 2026, sesi malam lanjutan)

> MAS-B · Angka 16 berkas mengacu pada sumber 935c36e. Manifest VPS distribusi mencakup 15 berkas karena JSON mentah probe broker dikecualikan.

Sesi Claude Code di laptop owner (Windows 11, ASUS VivoBook X412FL, jaringan rumah). Log **v1.75**.
Branch `claude/native-round2-20261214`, ditumpuk di atas `claude/native-acceleration-vps-20261214`
(`0ba6a86`, v1.74, belum ada PR). Basis main `bc2d4f5` (#107, v1.73). Saat mulai dan sebelum commit tidak ada
PR terbuka. Pekerjaan dilakukan di worktree terpisah agar tidak bentrok dengan sesi lain di checkout bersama.
Bukti tersanitasi: [`owner_evidence_20261214_native_round2/`](owner_evidence_20261214_native_round2/)
(`SHA256SUMS.txt`, `* -text`).

Sesi ini tidak membuka order, tidak menjalankan backtest, pilot, collector, L8, stress test atau ekspor
historis. Tidak ada upload Drive, transfer data owner, penghapusan data, atau pembelian VPS. Holdout dan
berkas campuran tersegel tidak dibuka. Satu-satunya perubahan sistem permanen adalah StartType W32Time,
dijalankan owner sendiri dengan hak Administrator sesudah dimintai izin. Rollback tersedia.

## 1. Ringkasan eksekutif

- **Akar masalah jam ditemukan, dan ada temuan kedua yang lebih penting.** (a) W32Time tidak jalan setelah
  boot karena StartType-nya diubah dari *Automatic* ke *Manual* pada 12 Des, dua kali dengan pola
  `auto → disabled → demand` dalam 2 detik (00:40 dan 11:04 WIB). Itu jejak khas `w32tm /unregister` +
  `/register`, yang mengembalikan layanan ke bawaan Windows. Owner sudah mengubahnya ke **Automatic (Delayed
  Start)** pukul 21:52 WIB. (b) **Jam sistem membeku selama laptop mati.** Pada 8 dari 8 periode mati/hibernasi
  sejak 5 Des, jam menyala dengan waktu saat laptop dimatikan. Lompatannya 5,9 jam sampai 23,9 hari, lalu
  dikoreksi belakangan oleh layanan waktu. Sleep biasa (8 Des) disinkronkan dengan benar dari jam perangkat
  keras. Ini indikasi kuat RTC tidak mendapat daya saat laptop dicabut, karena baterai utama tidak menyimpan
  muatan. Ini indikasi, belum bukti. **Setelah restart 22:18:** StartType bertahan (RUNNING), tetapi jam tidak tersinkron karena UDP 123 ke empat server NTP timeout. HTTPS normal, dan jam saat itu benar (+0,4 dtk).
- **Tick: Januari 2022 adalah batas cache yang teramati, bukan batas server yang terbukti.** Ke-60 berkas
  `.tkc` (2022-01 s.d. 2026-12, 1.337 MB) dibuat dalam satu unduhan 9 Des 22:10–22:18 yang berjalan mundur
  dan berhenti di 2022-01, walaupun permintaannya dari 2020. Kontinuitas di level bulan lengkap (60/60).
  Kelengkapan di dalam bulan tidak bisa dinilai tanpa membuka isi berkas.
- **Ekspor development bersih belum bisa dilakukan dengan alat yang ada.** Tahap `Full` di
  `scripts/mt5_history_export.py` dipatok ke 2020-01→2026-11, sehingga **mencampur validasi dan holdout**.
  Prosedur, manifest dan mandat yang dibutuhkan ditulis di §5. Tahap dev-only menjadi pekerjaan engineering.
- **OAuth:** grant `DriveOAuth` asli diperkirakan kedaluwarsa **±17 Des 22:0x WIB**, dan grant lane A
  **±21 Des 21:2x WIB**. Ini perkiraan dari metadata berkas, bukan dari isi token. Status *Testing* masih
  laporan owner dan belum diverifikasi.
- **Benchmark:** MT5 ringan, hanya +62–68 MB private / 99–151 MB WS dan 0,24% CPU saat stabil. Yang
  berat adalah Windows + VS Code + agen: RAM terpakai 5,7 GB dari 7,9 GB, CPU rata-rata 11,8%. Spesifikasi
  minimum VPS tetap 4 vCPU dedicated / 8 GB.
- **L8 tanpa agen siap secara prosedur, tidak dijalankan.** Pembungkus baru `tools/owner/l8_tanpa_agen.ps1`
  menolak mulai bila VS Code/Claude masih berjalan atau referensi review/EDR-L8-01 kosong. Ia mencatat
  stdout/stderr/exit/SHA/stempel waktu dan mencegah sleep selama run. Preflight, ambang 25% dan kontrak
  150 ms tidak disentuh.
- **Audit bukti v1.74: 16/16 hash OK**, dan trace yang di-commit identik dengan trace mentah laptop
  (setelah CRLF→LF). Timeline versi Drive memperlihatkan penolakan OA-NAT-03 bergantung pada **balapan waktu
  pembacaan**: objek yang dibaca pertama kali sesudah kenaikan versi lolos.
- **Tidak ada blocker yang tertutup.** L8 FAILED / PENDING NATIVE, OA-NAT-03 OPEN, B4 OPEN, B7 NOT
  ESTABLISHED, B17 OPEN, B22 OPEN (StartType bertahan setelah restart, NTP tidak terjangkau), Phase 04 BLOCKED, pilot
  NO-GO, profitabilitas UNKNOWN.

## 2. Status tugas

| Tugas | Status | Inti |
|---|---|---|
| 1 Windows clock persistence | **PARTIAL** — StartType bertahan setelah restart; sinkron NTP gagal (UDP 123 tidak terjangkau) | §3 |
| 2 Historical tick inventory | **PASS** (metadata) | §4 |
| 3 Clean development export readiness | **PARTIAL** — prosedur siap; alat belum punya tahap dev-only; tanpa ekspor | §5 |
| 4 OAuth continuity | **PASS** (read-only, perkiraan) | §6 |
| 5 VPS resource benchmark | **PASS** | §7 |
| 6 Unattended L8 preparation | **PASS** (prosedur + pembungkus teruji kering); L8 tidak dijalankan | §8 |
| 7 Audit kelengkapan bukti native | **PASS** dengan celah yang dicatat | §9 |

## 3. Tugas 1 — Persistensi jam Windows (B22)

### 3.1 Akar masalah W32Time

| Bukti (Event Log System / registry) | Nilai |
|---|---|
| Event 7040 W32Time | 12 Des 00:40:13 `auto start → disabled`, 00:40:15 `disabled → demand start`; 11:04:08 `demand → disabled`, 11:04:10 `disabled → demand` |
| Registry sebelum perubahan | `Start=3` (Manual), `DelayedAutostart=1` (sisa dari Automatic Delayed) |
| Trigger layanan | hanya *domain joined* dan satu *custom system state event*. Tidak ada trigger jaringan, jadi di laptop non-domain layanan ini praktis tidak pernah dinyalakan oleh trigger setelah boot |
| Tugas terjadwal `SynchronizeTime` | terakhir 14 Des 21:40, hasil 1056 (*service already running*) |
| Fast Startup | **aktif** (`HiberbootEnabled=1`). Shutdown biasa = hibernasi kernel |
| Batas koreksi | `MaxPos/NegPhaseCorrection = 54.000 dtk` (15 jam). Koreksi 21–57 jam tetap diterapkan (event 52, misalnya `offset 204226 seconds` pada 14 Des 20:54). Mekanismenya tidak diverifikasi |

Kesimpulan: penyebab layanan tidak berjalan setelah boot adalah **re-register 12 Des** yang mengembalikan
StartType ke Manual. Bukan kerusakan layanan. Sumber NTP (`time.windows.com`, `pool.ntp.org`) tidak berubah.

### 3.2 Perubahan yang diterapkan (izin owner)

Owner menjalankan `Desktop\XAUUSD-langkah\1_w32time_automatic_ADMIN.cmd` sebagai Administrator pukul
21:52:11 WIB. Isinya hanya `sc config w32time start= delayed-auto`, lalu mencatat keadaan sebelum dan
sesudahnya. Hasilnya: `DEMAND_START → AUTO_START (DELAYED)`, `Start=2`, `DelayedAutostart=1`, layanan
RUNNING, dan event 7040 tercatat 21:52:11.756. Rollback: `1b_w32time_rollback_ADMIN.cmd`
(`start= demand`). Kebijakan keamanan Windows tidak disentuh.

| Offset (w32tm stripchart) | Nilai |
|---|---|
| Sebelum, 21:49 vs `time.windows.com` (5) | +26,4 … +32,6 ms |
| Sebelum, 21:49 vs `pool.ntp.org` (3) | +25,3 / +25,9 ms, 1 timeout |
| Sesudah, 21:52 vs `time.windows.com` (5) | +23,9 … +52,5 ms |
| Sesudah, 22:02 vs `time.windows.com` (3) | +24,8 … +28,2 ms |

Semua offset di bawah target L8 0,1 dtk. Root Dispersion 1,83 dtk.

**Hasil setelah restart (owner, boot 22:18:12 WIB).** Restart dijalankan di akhir sesi, lalu owner menjalankan
`2_w32time_cek_setelah_restart.cmd` (baca saja) pada 22:21:51. Bukti:
[`w32time_after_restart.txt`](owner_evidence_20261214_native_round2/t1_jam/w32time_after_restart.txt) dan
[`t1_diagnosis_setelah_restart.txt`](owner_evidence_20261214_native_round2/t1_jam/t1_diagnosis_setelah_restart.txt).

| Pemeriksaan | Hasil |
|---|---|
| StartType bertahan | **PASS**: `AUTO_START (DELAYED)`, `RUNNING` tanpa campur tangan |
| Sinkron NTP otomatis | **GAGAL**: 3,5–6 menit setelah boot masih `Leap 3`, Stratum 0, sumber `Local CMOS Clock` |
| Jangkauan UDP 123 | **GAGAL**: stripchart dan probe UDP mentah ke `time.windows.com`, `pool.ntp.org`, `time.google.com`, `time.cloudflare.com` semuanya timeout. Di SSID rumah yang sama pukul 21:49 dan 22:02 masih berhasil. Profil jaringan sesudah restart: `Public` |
| Jam saat itu | benar: selisih dengan header HTTPS +0,4 dtk (restart singkat, charger terpasang) |
| Lanjutan 22:26–22:34 | UDP 123 kembali terjangkau 22:26:44, tetapi W32Time tetap tidak mencoba sinkron (tidak ada event sejak boot). Owner menjalankan `3_w32time_resync_ADMIN.cmd` (`w32tm /resync /force`, tidak permanen) 22:28:45 → Stratum 3, `pool.ntp.org`. Offset terhadap empat server (Microsoft, pool, Google, Cloudflare) sepakat **+0,43 dtk**, turun bertahap ±6 ms/menit (0,465 → 0,433). Belum di bawah target L8 0,1 dtk saat dicatat. Bukti: [`t1_sesudah_resync.txt`](owner_evidence_20261214_native_round2/t1_jam/t1_sesudah_resync.txt) |

Kesimpulan: perbaikan StartType terbukti bertahan. Setelah NTP terjangkau lagi, sinkron tetap butuh resync manual dan meninggalkan offset ±0,43 dtk yang dikoreksi perlahan, jadi **B22 belum lulus** karena sinkronisasi tidak terjadi
selama UDP 123 tidak terjangkau. Penyebab putusnya UDP 123 (router, ISP, atau profil jaringan) belum
ditentukan. Firewall dan kebijakan keamanan tidak diubah. Akibatnya, gate jam preflight akan gagal sampai NTP
terjangkau lagi. Itu perilaku yang benar (fail-closed). Langkah berikutnya, baca saja: ulangi
`2_w32time_cek_setelah_restart.cmd` nanti atau besok di Wi-Fi rumah. Bila NTP tetap terblokir, cek router atau
coba jaringan lain.

### 3.3 RTC, baterai dan Fast Startup (nondestruktif)

Riwayat `Kernel-General` id 1 sejak 1 Des, dengan lompatan > 60 dtk
([`t1_eventlog_jam.txt`](owner_evidence_20261214_native_round2/t1_jam/t1_eventlog_jam.txt)):

| Dikoreksi (WIB) | Jam lama (UTC) | Lompatan | Sumber koreksi |
|---|---|---|---|
| 05 Des 10:46 | 11 Nov 07:02 | 23,9 hari | layanan (reason 1) |
| 08 Des 08:07 | 05 Des 07:59 | 65,1 jam | layanan |
| 08 Des 08:20 / 11:30 / 15:44 | — | 5,7 mnt / 2,7 jam / 3,0 jam | **jam perangkat keras saat resume dari sleep (reason 2)** |
| 08 Des 21:46 | 08 Des 08:47 | 6,0 jam | layanan |
| 09 Des 21:27 | 08 Des 15:49 | 22,6 jam | layanan |
| 10 Des 21:25 | 09 Des 16:43 | 21,7 jam | layanan |
| 11 Des 21:22 | 10 Des 16:11 | 22,2 jam | layanan |
| 12 Des 09:55 | 11 Des 17:40 | 9,3 jam | layanan |
| 14 Des 20:54 | 12 Des 05:10:41 | **56,7 jam** | layanan (event 52) |

Kasus 14 Des paling bersih. `LastBootUpTime` masih 12 Des 12:06 dan *unbiased interrupt time* (tanpa sleep)
hanya 0,98 jam, jadi laptop tidak boot ulang melainkan hibernasi/suspend sejak 12 Des 12:10:41. Saat
bangun 14 Des, jam sistem masih menunjukkan **tepat** 12 Des 05:10:41Z, selisih 16 ms dari event terakhir
sebelum suspend. Tidak ada sinkronisasi dari jam perangkat keras (reason 2) seperti pada sleep 8 Des. Event
6013 mencatat uptime 240 dtk.

Baterai: `PowerOnline=True` sekaligus `Discharging=True`, dan `RemainingCapacity=0` (FullChargedCapacity
37.130 mWh). Laporan WMI tidak konsisten dan baterai tidak menyimpan muatan. BIOS AMI X412FL.302 (2019).

**Tafsiran (indikasi kuat, belum bukti):** bila laptop mati/hibernasi lalu charger dicabut, RTC tidak
mendapat daya sehingga waktu tidak berjalan, dan Windows melanjutkan dari waktu terakhirnya. Fast Startup
memperbesar dampaknya karena "Shut down" juga menjadi hibernasi. Konsekuensi operasional:

1. Setiap kali menyala, jam bisa salah berjam-jam sampai berhari-hari selama ±1–2 menit pertama, sampai
   W32Time menyinkronkan. Kini W32Time Automatic, tetapi ia butuh jaringan non-kantor.
2. Proses yang mencatat waktu (MT5, collector, uji L8) tidak boleh mulai sebelum sinkron. Gate jam preflight
   (`w32tm` tersinkron dan selisih header HTTPS ≤ 2 dtk) sudah menutup ini, jadi jangan dilewati.
3. Koreksi di atas 15 jam selama ini diterapkan, tetapi bila suatu saat ditolak, jam tetap salah dan preflight
   akan gagal (fail-closed).

Uji pembeda yang tidak merusak (keputusan owner, belum dijalankan): matikan laptop semalam **dengan charger
tetap tersambung**. Bila jam tidak meloncat besok, hipotesis daya RTC menguat. Penggantian baterai atau
servis RTC dan menonaktifkan Fast Startup adalah keputusan owner. Sesi ini tidak mengubah keduanya.

## 4. Tugas 2 — Inventaris tick historis (metadata saja)

Sumber: data dir terminal `C:\Program Files\MetaTrader 5` (`D0E8…`), server `XMGlobal-MT5 2`. Hanya nama,
ukuran, waktu buat dan waktu tulis yang dibaca ([`t2_inventaris_cache_mt5.txt`](owner_evidence_20261214_native_round2/t2_t3_data/t2_inventaris_cache_mt5.txt)).
Berkas bulan 2023–2026 juga memuat periode validasi dan holdout. Isinya tidak dibuka.

| Tahun | Berkas `.tkc` | Total | Rata-rata/bulan | Min–maks |
|---|---|---|---|---|
| 2022 | 12/12 | 172,4 MB | 14,4 MB | 8,1–19,0 |
| 2023 | 12/12 | 187,1 MB | 15,6 MB | 12,2–19,4 |
| 2024 | 12/12 | 261,4 MB | 21,8 MB | 11,3–27,5 |
| 2025 | 12/12 | 312,0 MB | 26,0 MB | 18,3–38,8 |
| 2026 | 12/12 (Des parsial) | 404,2 MB | 33,7 MB | 11,5–45,2 |
| **Total** | **60, tanpa bulan hilang** | **1.337 MB** | | |

- Simbol lain: `GOLD24-7` hanya `ticks.dat`, 123 KB (tanpa histori). Data dir kedua `BB16…`
  (`C:\Program Files\XM Global MT5`): GOLD tick hanya 2026-12 (1,95 MB). Server lain (`MT5 12`, `MT5 15`)
  tanpa tick GOLD.
- Bar M1 `history/GOLD`: `2016.hcc` (parsial, 8,8 MB) dan `2017–2026.hcc` ±21 MB per tahun. Ukuran tahun
  2017–2025 seragam, konsisten dengan tahun penuh.
- **Januari 2022.** Semua berkas tick dibuat 9 Des 22:10–22:18 dalam urutan mundur (`202612` dibuat 22:10,
  `202201` dibuat 22:18). Laporan 9 Des (insiden I1) mencatat permintaan dimulai 2020, tetapi sinkronisasi
  berhenti sendiri di 2022-01. `202201.tkc` (8,1 MB) adalah bulan terkecil, tetapi Januari memang lebih sepi.
  Ukurannya tidak membuktikan bulan itu parsial ataupun penuh. **Status: batas awal cache yang teramati,
  indikasi batas server, belum terbukti.** Pembuktian butuh salah satu dari dua hal, dan keduanya butuh
  mandat owner: (a) probe `copy_ticks_range` sangat kecil untuk satu jam di Desember 2021 (memicu unduhan,
  jadi dilarang malam ini), atau (b) pernyataan tertulis XM.
- Kontinuitas di dalam bulan (gap antar tick, akhir pekan, jam rollover) **tidak dapat dinilai** dari
  metadata.

**Estimasi ruang 2020–2026** (diukur = dari berkas yang ada; estimasi = turunan, asumsi disebut):

| Komponen | Ukuran | Dasar |
|---|---|---|
| Tick MT5 biner 2022–2026 | 1,34 GB | diukur |
| Tick 2020–2021 setara biner MT5 (sumber lain) | 0,35–0,69 GB | estimasi: 24 bln × 14,4 MB (rata 2022) s.d. ×2 (rasio ZIP HistData 2020-03/2022-12 = 2,0) |
| Tick 2020–2026 CSV (ekspor) | 5–12 GB | estimasi: biner × 3–6 |
| Jalur HistData raw + 3 layer (83 bln) | 9,4–29,1 GB | [model Phase 02B](PHASE_02B_HISTDATA_STORAGE_ESTIMATE.md) |
| Bar M1 2020–2026 CSV | ±0,15 GB | dev 62 MB diukur, × 7/3 |
| Cadangan staging dan versi (×2) | +100% | asumsi |
| **Total historis yang disarankan dicadangkan** | **≤ 60 GB** | jumlah batas atas dibulatkan |

Ruang yang ada sekarang di laptop: C: bebas 151 GiB.

## 5. Tugas 3 — Kesiapan ekspor development bersih (2020–2022)

### 5.1 Ketersediaan sumber

| Produk | Status | Catatan |
|---|---|---|
| M1 2020–2022 | **ADA**, terpisah fisik | `data/XAUUSD_M1_2020_2022.csv` 64.954.883 B (9 Des); SHA per log `a5d935ee…`; 1.062.423 bar; D-TZ Europe/Athens DECIDED (v1.47) |
| M15 2020–2022 | **ADA**, terpisah fisik | `data/XAUUSD_M15_2020_2022.csv` 8.843.658 B; SHA per log `335d2db9…`; 70.905 bar; **D-TZ M15 PENDING** |
| M5 2020–2022 | **TIDAK ADA** | dapat diturunkan dari M1 (resampling deterministik) atau diekspor; keduanya butuh keputusan |
| Tick 2022 | ada di cache MT5 (172 MB biner) | hanya bisa diambil lewat API; jangan membaca `.tkc` langsung |
| Tick 2020–2021 | **TIDAK TERSEDIA** dari MT5 XM | butuh sumber independen (Dukascopy/HistData) dan keputusan hak simpan (D-SCOPE) |
| Berkas campuran `data/XAUUSD_M15.csv` | **tersegel** | memuat validasi + holdout; tidak dibuka |

Malam ini tidak ada berkas yang di-hash ulang. Hash development lewat `hash_sumber` butuh mandat (v1.74 §7).

### 5.2 Celah alat (engineering, tidak diubah sesi ini)

`scripts/mt5_history_export.py` hanya mengenal tiga tahap:

- `Probe`: 5 menit pada hari terdaftar.
- `Pilot`: 60 menit pada hari terdaftar, termasuk `2023-03-13` dan `2026-03-09`. Keduanya di luar
  development.
- `Full`: dipatok ke `TARGET_START/END` = 2020-01 → 2026-11, artinya **melewati batas validasi
  (2023-01-01) dan holdout (2025-01-01)**.

Tidak ada tahap yang membatasi akhir jendela ke 2023-01-01 UTC. Yang dibutuhkan: tahap baru, misalnya `Dev`
dengan kode persetujuan sendiri (contoh `ACQUIRE-DEV-2020-01-TO-2022-12`), plafon keras
`end ≤ 2023-01-01T00:00Z` sama dengan `PLAFON_DEVELOPMENT` di `xauusd/kualifikasi/pisah.py`, tes mutasi
(jendela 1 menit melewati plafon harus ditolak), dan review independen. **Ini pekerjaan agent cloud**,
bukan laptop.

### 5.3 Prosedur ekspor bersih (siap, belum dijalankan)

Prasyarat: tahap dev-only sudah merge dan direview, mandat owner tertulis (§5.4), preflight lulus, jaringan
rumah, W32Time tersinkron, MT5 demo dengan `tradeapi_disabled=true`.

1. Worktree terpatok pada SHA alat yang direview; venv 3.12.10; `pip freeze` dicatat.
2. `python -m scripts.mt5_history_export preflight --terminal "C:\Program Files\MetaTrader 5\terminal64.exe" --server "XMGlobal-MT5 2"`.
3. `acquire … --symbol GOLD --kind m1 tick --start 2020-01-01T00:00 --end 2023-01-01T00:00 --stage Dev --approval <kode mandat> --output <folder privat di luar repo>`.
   Waktu dalam UTC; alat memetakan jam server lewat sampel jam.
4. Verifikasi: hitung baris dengan stempel ≥ 2023-01-01T00:00Z, **harus 0**. `cekdata` eksplisit dengan zona
   yang diputuskan. M15 hasil resampling M1 dibandingkan dengan M15 `335d2db9`. Jalankan
   `python -m xauusd.kualifikasi pisah` dalam mode verifikasi atas sumber (berhenti di EOF,
   `identik_dengan_sumber: true`).
5. SHA-256 sebelum/sesudah setiap berkas; folder bukti dengan `SHA256SUMS.txt`, `* -text`.
6. Jangan pernah meminta jendela yang menyentuh 2023+ di sesi yang sama. Cache terminal yang sudah memuat
   2023–2026 tidak dibaca.

**Manifest per berkas (wajib):** sumber (server, simbol, build terminal, jenis akun DEMO), SHA alat, tahap
dan kode persetujuan, `mandat_id`, jendela `[2020-01-01, 2023-01-01)` UTC, jenis (`m1`/`tick`), jumlah baris,
stempel pertama/terakhir (UTC dan server), SHA-256, ukuran byte, keputusan zona (D-TZ ref) dan versi
`tzdata`, hasil `cekdata`, hasil verifikasi `pisah`, `holdout_access: false`, operator, stempel mulai/selesai,
dan offset jam host saat ekspor.

### 5.4 Mandat owner yang dibutuhkan

1. Mandat tertulis ekspor development saja (jendela, jenis data, lokasi simpan privat, kode persetujuan).
2. Keputusan D-TZ untuk M15 `335d2db9` (M1 sudah DECIDED).
3. M5: diturunkan dari M1 atau diekspor terpisah.
4. Tick 2020–2021: sumber independen dan hak simpannya, atau terima bahwa tick dev hanya 2022.
5. Izin probe kecil batas tick server (§4), bila ingin memastikan Januari 2022.

## 6. Tugas 4 — Kontinuitas OAuth (read-only)

Hanya metadata berkas (nama, ukuran, waktu) yang dibaca. `state.dpapi` dan `client.oauth.json` tidak dibuka,
disalin atau diunggah. `inspect`/`refresh` tidak dijalankan, karena keduanya menyentuh token dan butuh izin
terpisah.

| Instalasi | `installation.locked` | `state.dpapi` terakhir ditulis | Perkiraan kedaluwarsa (Testing = 7 hari sejak grant) |
|---|---|---|---|
| `DriveOAuth` (asli) | 10 Des 22:08 WIB | 12 Des 11:41 WIB | **±17 Des 22:0x WIB**, sesuai perkiraan v1.50/v1.59 |
| `DriveOAuth-OA-NAT-03-a` (lane A) | 14 Des 21:21 WIB | 14 Des 21:26 WIB | **±21 Des 21:2x WIB** |

- Status aplikasi **Testing** masih **laporan owner** (v1.43–v1.44: External/Testing, klien Desktop,
  `drive.file`, owner sebagai test user). Laptop tidak bisa memverifikasinya tanpa membuka Google Cloud
  Console. Owner bisa mengeceknya di *APIs & Services → OAuth consent screen → Publishing status*.
- Perkiraan di atas mengasumsikan grant dibuat saat instalasi. Bila `state.dpapi` 12 Des 11:41 berasal dari
  `reauthorize` dan bukan `refresh`, kedaluwarsanya mundur ke ±19 Des. Ini tidak bisa dibedakan tanpa
  membaca state.
- Perilaku saat kedaluwarsa sudah diverifikasi di kode: `invalid_grant` → exit 2
  `AUTHORIZATION_REQUIRED_OR_REFUSED`, tidak ada tulisan Drive, state tidak dihapus.

**Prosedur reauthorization (siap, butuh izin owner per kejadian):**

1. Preflight Drive lulus di jaringan rumah dan jam tersinkron.
2. `inspect` menghasilkan exit 2 `AUTHORIZATION_REQUIRED_OR_REFUSED`, yang mengonfirmasi kedaluwarsa. Jangan
   reauthorize sebelum terkonfirmasi.
3. Owner membuka PowerShell biasa (butuh TTY, jadi dari berkas `.cmd` di Desktop dan bukan dari agen), lalu
   menjalankan `python -m scripts.low_storage.drive_diagnostic reauthorize` di worktree terpatok. Login
   dilakukan di peramban, akunnya sama.
4. Harapan keluaran `REAUTHORIZED_RECONCILED`. Sesudahnya `inspect` harus menghasilkan `READ_ONLY_OK` dengan
   identitas yang sama.
5. Lane A memakai `drive_reliability --lane a authorize`. Lane tidak perlu di-reauthorize kecuali lane itu
   akan dipakai lagi sesudah OA-NAT-03 diperbaiki.

**Evaluasi provisioning OAuth di Windows VPS:**

- `state.dpapi` terikat user + mesin, jadi **tidak bisa dan tidak boleh dipindah**. Grant baru dibuat di VPS
  lewat sesi RDP interaktif, karena `authorize` butuh TTY dan peramban.
- `client.oauth.json`: pilihannya diunduh ulang langsung di VPS oleh owner, membuat klien Desktop baru khusus
  VPS (lebih bersih karena bisa dicabut terpisah), atau tidak memakai Drive di VPS.
- Dalam mode Testing, grant VPS kedaluwarsa tiap 7 hari, sehingga owner harus RDP mingguan untuk
  reauthorize. Bila ini terlalu berat, owner perlu memutuskan status Production. Apakah `drive.file` butuh
  verifikasi Google harus dicek owner di Console; jangan diasumsikan.
- Lane Drive di VPS tetap menunggu perbaikan OA-NAT-03 dan tidak dijalankan sebelum itu.

## 7. Tugas 5 — Benchmark sumber daya (untuk estimasi VPS)

Pengukuran berurutan, masing-masing 90 detik dengan sampel tiap 2 detik
([`t5_benchmark/`](owner_evidence_20261214_native_round2/t5_benchmark/)). VS Code dan sesi agen tetap
berjalan, karena keduanya host sesi ini, sehingga "idle" berarti **idle dengan agen**.

| Fase (WIB) | CPU total rata / p95 / maks | RAM tersedia rata (min) | MT5 CPU | MT5 WS / private |
|---|---|---|---|---|
| A — MT5 jalan (21:55) | 17,0 / 34,9 / 68,7 % | 2.270 (2.220) MB | 0,24 % | 99 / 68 MB |
| B — MT5 ditutup owner (21:59) | **11,8 / 13,8 / 16,5 %** | **2.378 (2.292) MB** | — | — |
| C — MT5 dibuka ulang, 90 dtk pertama (22:00) | 15,0 / 21,3 / 43,3 % | 2.362 (2.059) MB | 1,07 % | 151 / 62 MB, **puncak WS 224 MB** |

Percobaan pertama fase A (sampler bug, hanya CPU total) memberi rata-rata 11,7%, p95 15,2%. Lonjakan 69%
di fase A berasal dari aktivitas latar Windows (Windows Modules Installer berpindah start type 21:40–21:45),
bukan dari MT5.

- **RAM:** total 7,85 GiB. Terpakai saat idle dengan agen ±5,7 GB. VS Code 1,8 GB private (13 proses),
  `svchost` 1,3 GB WS, agen keamanan endpoint ±0,1 GB. Tanpa VS Code dan agen, perkiraan terpakai ±3,6–3,9 GB
  (estimasi, tidak diukur).
- **MT5 menambah** ±60–70 MB private dan 100–150 MB WS saat stabil, puncak ±224 MB saat startup. CPU 0,2–1%
  mesin.
- **Disk:** data dir MT5 utama 2,26 GB (`bases` 2,21 GB, tick GOLD 1,34 GB), data dir kedua 0,51 GB,
  instalasi 0,34 GB; worktree/venv QuantLab 2,9 GB; `XAUUSD QuantLab` 0,19 GB; C: bebas 151 GiB.
- **Koneksi MT5:** login 21:27:22 lalu tidak ada satu pun baris `lost`/`disconnect` sampai 21:58. Sesudah
  dibuka ulang 22:00:48, login 22:00:52.9 (4,1 dtk). Ping 191–194 ms lewat *Access Server SG*.
  `terminal_info`: `connected=true`, `trade_allowed=false`, `tradeapi_disabled=true`, build 6380, DEMO.
- **Offset jam:** +24 … +53 ms sepanjang benchmark.

**Revisi estimasi VPS** (menggantikan v1.74 §8.4 hanya pada poin yang berubah):

| Kelas | vCPU | RAM | Disk | Perubahan dan alasan |
|---|---|---|---|---|
| Minimum | 4 vCPU **dedicated** | 8 GB | 150 GB SSD | tetap. MT5 hanya ±0,15–0,25 GB; beban dominan adalah uji L8/pytest (DC-IQA-01 sensitif kontensi; transformasi tick HistData puncak 1,5 GiB RSS) dan Windows Server ±2,5–3,5 GB. 6 GB tidak dianjurkan (sisa < 1 GB untuk suite) |
| Ideal | 6–8 vCPU dedicated | 16 GB | 250–300 GB NVMe | tetap. Data historis ≤ 60 GB (§4) + staging collector 90 hari (238,9 GiB model Paket 3/7) |

Region: ping terukur melewati access server Singapura (191 ms dari rumah). Lokasi server XM tidak diketahui,
jadi kandidat region (Singapura dan lainnya) tetap harus diukur dari VPS kandidat, bukan dari laptop.
Instans burstable tetap tidak dianjurkan.

## 8. Tugas 6 — Persiapan L8 tanpa pengawasan

**Status prasyarat, tidak berubah malam ini.** Review independen P1-01/02 (`e9d430e`) masih PENDING,
EDR-L8-01 masih menunggu owner, dan sinkron NTP setelah restart belum berhasil (StartType sudah bertahan). **L8 tidak
dijalankan.**

**Pembungkus baru** `tools/owner/l8_tanpa_agen.ps1` (Windows PowerShell 5.1):

- Memanggil `tools\owner\uji_l8_native.ps1` **tanpa perubahan**. Preflight resmi tetap berjalan di dalam paket
  dengan ambang yang sama: CPU ≤ 25%, RAM ≥ 2 GiB, MT5 tertutup, jam, jaringan. Kontrak 150 ms, empat slot,
  `-Ulang 30` dan kriteria penerimaan tidak disentuh. Run yang gagal tidak diulang.
- **Menolak mulai (exit 3)** bila `Code.exe`/`claude.exe` berjalan, `-ReviewRef` atau `-EdrL8Ref` kosong,
  HEAD bukan `-Sha`, atau worktree kotor.
- Mencatat ke `%USERPROFILE%\xauusd_evidence\l8run_<stamp>\`: `pembungkus.txt` (stempel UTC per baris, host,
  HEAD, SHA-256 paket/preflight/pembungkus, referensi prasyarat, aplikasi yang berjalan, W32Time
  sebelum/sesudah, exit paket, durasi, folder `l8_*` yang dibuat), `stdout.txt`, `stderr.txt`,
  `w32tm_sebelum/sesudah.txt`, dan `SHA256SUMS.txt`.
- `-TungguTenang 120` adalah jeda sebelum paket dimulai agar sisa beban dari menutup aplikasi reda. Ini
  prosedur, bukan perubahan metode preflight. PF-01 tetap menjadi scope cloud.
- Mencegah sleep (`SetThreadExecutionState`) **hanya selama pembungkus hidup**, karena laptop diatur sleep AC
  60 menit dan hibernate 3 jam. Pengaturan daya tidak diubah.

Uji malam ini (tanpa paket L8, [`t6_l8/`](owner_evidence_20261214_native_round2/t6_l8/)):

- `-UjiKering`: lima alasan penolakan tercatat, paket tidak dipanggil, exit 0.
- Jalur nyata dengan VS Code terbuka: exit 3, tidak ada folder `l8_*` baru.
- Mekanisme pengalihan stdout/stderr/exit diuji dengan skrip tiruan di path berspasi: exit 7 tertangkap dan
  kedua aliran terpisah. Jalur ini belum pernah dijalankan dengan paket L8 asli.

**Prosedur owner (sesudah prasyarat lengkap):**

1. Laptop di rumah, charger tersambung, W32Time tersinkron NTP (`w32tm /query /status` bukan Local CMOS Clock).
2. Simpan pekerjaan. Tutup Chrome/Edge, MT5 (File → Exit), lalu **VS Code**. Menutup VS Code ikut menutup
   Claude Code.
3. Start → ketik "Windows PowerShell" → buka biasa, bukan Administrator.
4. Jalankan perintah yang disiapkan agen sebelumnya, dalam satu baris:
   `cd <worktree kandidat>; powershell -NoProfile -ExecutionPolicy Bypass -File tools\owner\l8_tanpa_agen.ps1 -Sha <sha40> -Venv <venv> -ReviewRef "<ref>" -EdrL8Ref "<ref>"`.
5. Jangan sentuh laptop sampai muncul baris `Bukti pembungkus: …`. Durasi belum terukur native; perkiraannya
   puluhan menit.
6. Buka VS Code lagi. Sesi agen berikutnya membaca folder `l8run_*` dan `l8_*`. **L8 PASS hanya ditetapkan
   lewat review independen atas bukti ditambah keputusan owner.** Pembungkus tidak menilai.

Agen berikutnya menyiapkan perintah langkah 4 sebagai berkas `.cmd` di `Desktop\XAUUSD-langkah\` setelah SHA
kandidat dan referensi review diketahui. Malam ini berkas itu sengaja belum dibuat, karena SHA yang direview
belum ada.

## 9. Tugas 7 — Audit kelengkapan bukti native

### 9.1 Verifikasi 16 hash (bukti v1.74)

`SHA256SUMS.txt` di `owner_evidence_20261214_native_vps/` memakai akhir baris CRLF. Akibatnya
`sha256sum -c` langsung gagal membaca nama berkas, padahal ini masalah format dan bukan hash yang salah.
Dengan `tr -d '\r' < SHA256SUMS.txt | sha256sum -c -`: **16/16 OK**. Daftar berkas cocok persis dengan isi
folder (16 = 16). Trace `a1–a4` yang di-commit identik byte demi byte dengan trace mentah laptop
(`%LOCALAPPDATA%\QuantLab\oanat03-ev-20261214`) setelah CRLF→LF. Hash modul di bukti (`drive.py`
`a108ae9c…`, `drive_reliability.py` `f1249513…`) sama dengan main `bc2d4f5`. Pemindaian ulang folder bukti
untuk `Bearer`, `ya29.`, `upload_id`, URL, email, username, `refresh_token`, `client_secret` dan SSID
menghasilkan **0**.

### 9.2 Kelengkapan bukti OA-NAT-03

| Ada | Belum ada / celah |
|---|---|
| hash modul, hasil pytest sintetis (40 passed, 1 xfailed), transkrip lane A dengan exit dan stempel UTC, trace a1–a4, hitungan F0−F1 (di laporan) | pytest hanya ringkasan (tanpa `-rA`/JUnit yang menyebut tes xfail) |
| | trace **tidak merekam** `modifiedTime`, `headRevisionId`, `md5Checksum`, nama, parent, `appProperties`, `lastModifyingUser`, sehingga **penyebab** kenaikan versi di sisi Google tidak bisa diatribusikan |
| | skrip pemanggil `Invoke-Lane.ps1` (scratchpad sesi v1.74) tidak ikut di bukti; perintah lengkap hanya tersirat dari transkrip |
| | `pip freeze` venv Drive dan SHA worktree `f151155` hanya ada di teks laporan, tidak sebagai berkas bukti |
| | restore A5, lane B/C: tidak dijalankan (sesuai keputusan v1.74) |

### 9.3 Timeline versi per fixture (UTC, dari trace; `W` = respons tulis terakhir)

| Fixture | W | v1 terakhir terlihat | v2 pertama terlihat | Jendela kenaikan | Hasil pin |
|---|---|---|---|---|---|
| reservation (373 B) | 14:23:01.984 | +422 ms | +1.328 ms | (0,42; 1,33] dtk | ditolak di a1, lolos di a2 |
| empty (0 B) | 14:23:51.453 | tidak pernah | +437 ms | ≤ 0,44 dtk | **lolos sekali jalan** (baca pertama sudah v2) |
| one-byte (1 B) | 14:24:00.859 | +453 ms | +2.125 ms | (0,45; 2,13] dtk | ditolak di a2, lolos di a3 |
| multi-chunk (26.214.400 B, 4 PUT: 308×3, 200) | 14:25:07.968 | +485 ms | +1.422 ms | (0,49; 1,42] dtk | ditolak di a3, lolos di a4 |
| publication (853 B) | 14:26:19.562 | +688 ms | +1.610 ms | (0,69; 1,61] dtk | ditolak di a4 → `UPLOADED_NOT_PUBLISHED` |

**Yang berubah:** hanya `version`, tepat sekali `1 → 2`, pada 5/5 objek baru.

**Yang tidak berubah:** `size`, `sha256_prefix` dan `trashed` di semua 57 pembacaan objek. Objek tetap v2
sampai pembacaan terakhir di a4 (hingga 14:26:21) dan status +10 menit (14:36). Versi folder tetap `1` walau
anak bertambah. Status 404 hanya muncul pada cek keberadaan sebelum tulis. Tidak ada versi turun (H2 tidak
teramati).

**Pola penting untuk perbaikan:** penolakan terjadi ketika pembacaan pin jatuh **sebelum** kenaikan versi
(v1 terlihat sampai +688 ms) dan pembacaan verifikasi berikutnya jatuh sesudahnya. Objek `empty` lolos karena
pembacaan pertamanya (+437 ms) sudah sesudah kenaikan. Jadi hasil per objek bergantung pada balapan waktu.
Setiap `resume` hanya mem-pin objek yang tertunda lalu tersandung di objek baru berikutnya, sehingga
dibutuhkan satu resume per objek baru.

### 9.4 Handoff engineering untuk agent cloud (presisi; tidak diimplementasikan di laptop)

1. **OA-NAT-03 (penulis ≠ reviewer).** Pilih salah satu desain, lalu kunci dengan tes:
   - **(A) penerimaan satu kenaikan:** terima tepat satu `v → v+1` pada objek yang dibuat sesi itu, dengan
     `size`, `sha256`, nama dan parent sama, dalam jendela terbatas (data: ≤ 2,13 dtk; margin usulan ≤ 10 dtk);
     sesudahnya re-pin ke `v+1`.
   - **(B) pin setelah stabil:** tunda pin sampai dua pembacaan berjarak ≥ 3 dtk memberi versi sama.
   - Semua perubahan lain tetap ditolak: kenaikan kedua, versi turun, checksum/ukuran berubah. Tes regresi
     wajib meniru urutan a1–a4: v1 terlihat lalu v2, v2 sejak baca pertama, dan multi-chunk 308.
   - Strict xfail yang ada harus berubah status secara sengaja.
2. **Diagnostik trace (scope cloud, opsional sebelum perbaikan):** tambahkan `modifiedTime`, `headRevisionId`,
   `md5Checksum` ke trace metadata, tanpa nilai rahasia, agar run berikutnya bisa membedakan pemrosesan
   sisi server.
3. **Format bukti:** tulis `SHA256SUMS.txt` dengan LF (`-Encoding ascii` + `\n`), atau dokumentasikan
   `tr -d '\r'`. Sertakan skrip pemanggil, `pip freeze` dan JUnit pytest di folder bukti.
4. **Ekspor dev-only** (§5.2), **PF-01** (sampling CPU preflight), **review independen** P1-01/02, P7-01, Q25:
   tetap di cloud seperti v1.74 §9.
5. Lane B/C dan restore A/B/C menunggu (1) merge + review. Grant lane A kedaluwarsa ±21 Des.

## 10. Blocker dan keputusan owner

| Item | Status sesudah sesi | Butuh |
|---|---|---|
| B22 jam | OPEN — StartType Automatic (Delayed) diterapkan dan bertahan setelah restart; NTP tidak sinkron (UDP 123 timeout); temuan RTC membeku saat mati | owner: ulangi `2_w32time_cek_setelah_restart.cmd` sampai NTP terjangkau, cek router bila tetap terblokir; keputusan uji semalam dengan charger, baterai/servis, Fast Startup |
| B20/L8 | FAILED / PENDING NATIVE; tidak ada run | review independen P1-01/02, **EDR-L8-01**, lalu pembungkus §8 |
| OA-NAT-03 / B4 | OPEN; timeline + handoff presisi | engineering cloud (§9.4) |
| B7 | NOT ESTABLISHED | — |
| B17 | OPEN; tidak disentuh | jawaban tertulis XM (komisi/slippage) |
| Data historis / Q25 / D-01 | NOT QUALIFIED / OPEN | mandat §5.4, D-TZ M15, tahap dev-only |
| OAuth | grant asli ±17 Des 22:0x WIB | izin reauthorize per kejadian; status Testing vs Production |
| VPS | NOT READY; estimasi diperbarui §7 | izin pembelian, region, anggaran |

Keputusan owner baru malam ini:

1. **Restart laptop** untuk verifikasi persistensi W32Time, di akhir sesi dan sesudah branch didorong.
2. Uji pembeda RTC: matikan laptop semalam dengan charger tetap tersambung (ya/tidak).
3. Fast Startup: biarkan aktif atau nonaktifkan (perubahan permanen, butuh izin terpisah).
4. Baterai/RTC: servis atau ganti baterai (di luar repo).
5. Mandat ekspor development (§5.4, lima butir).
6. Reauthorize `DriveOAuth` asli sesudah ±17 Des, hanya bila Drive akan dipakai sebelum OA-NAT-03 diperbaiki.

Keputusan yang diambil owner malam ini: **W32Time StartType → Automatic (Delayed Start)**, diterapkan 21:52 WIB.

## 11. Pengurangan ketergantungan laptop

- **L8 tidak lagi butuh agen aktif.** Pembungkus §8 menjalankan dan mencatat semuanya dari PowerShell biasa.
  Agen hanya membaca hasil sesudahnya. Konflik "VS Code harus ditutup padahal agen berjalan di VS Code"
  (PF-02) terselesaikan secara prosedur.
- **Akar jam diketahui dan diperbaiki pada level layanan.** Gate jam yang sebelumnya gagal tiap boot tidak
  lagi butuh `net start w32time` manual, StartType terbukti bertahan; sinkron NTP masih bergantung pada UDP 123 yang terjangkau.
- **Handoff OA-NAT-03 cukup presisi untuk dikerjakan cloud tanpa run laptop baru**: jendela waktu, field
  berubah/tidak berubah, dan urutan untuk tes regresi.
- **Celah ekspor dev-only teridentifikasi di kode.** Engineering bisa menyiapkannya di cloud, sehingga laptop
  hanya dibutuhkan untuk eksekusi akhir yang dimandatkan.
- **Estimasi VPS kini didasarkan pada pengukuran MT5 yang sebenarnya**, bukan asumsi.

## 12. Bukti

[`owner_evidence_20261214_native_round2/`](owner_evidence_20261214_native_round2/) (20 berkas, `SHA256SUMS.txt` LF):

- `t1_jam/`: konfigurasi W32Time sesudah perubahan, Event Log jam/boot/sleep sejak 1 Des, log perubahan owner
  (sebelum/sesudah), offset, batas koreksi, skrip pengumpul.
- `t2_t3_data/`: inventaris cache MT5 (metadata).
- `t5_benchmark/`: sampel CPU/RAM per 2 dtk (`*_sampel.txt`, format CSV, bukan data pasar) dan ringkasan fase A/B/C, koneksi MT5, skrip sampler.
- `t6_l8/`: keluaran uji kering dan uji penolakan pembungkus.
- `t7_audit/`: verifikasi 16 hash, perbandingan trace mentah, timeline OA-NAT-03 dan skripnya.

Username dan SSID disamarkan. Nomor akun MT5 dan IP publik tidak dicatat. Bukti mentah ada di
`%USERPROFILE%\xauusd_evidence\native_r2_20261214\` dan `l8run_*` di laptop.

Batasan: satu host, satu malam. "Idle" berarti idle dengan agen. Tafsiran RTC belum diuji. Sinkron NTP
setelah restart gagal (UDP 123). Jalur nyata pembungkus L8 belum dijalankan dengan paket L8 asli. Penulis laporan ini
sama dengan pelaksana, jadi review independen atas bukti tetap diperlukan.
