# Eksekusi native owner — 11 Desember 2026, sesi lanjutan (±22:40–23:15 WIB)

Sesi Claude Code lokal di laptop owner, lanjutan dari [laporan 11 Des](XAUUSD_OWNER_EXECUTION_20261211.md)
(draft PR #75, `302ddf8`, log v1.45). Branch `owner/execution-20261211-lanjutan` bercabang dari `302ddf8`.
Worktree terpisah di `%LOCALAPPDATA%\QuantLab\owner-20261211-lanjutan`. Branch PR #75 tidak diubah.
Bukti mentah ada di [`owner_evidence_20261211_lanjutan/`](owner_evidence_20261211_lanjutan/README.md).

**Tidak ada order, pilot, collector operasional, sinyal, backtest, akses holdout, request tick historis,
upload/resume Drive, atau penghapusan data. Kode repo, timeout, dan assertion tidak diubah.** Suite Windows
penuh tidak diulang. Hanya satu tes (DC-IQA-01) yang dijalankan, 10 kali, dengan instrumentasi pasif.

## 1. Ringkasan

| Tugas | Hasil |
|---|---|
| 1 Preflight | `main` = `9c400be` (v1.44). PR terbuka hanya #75 (draft, v1.45). Tidak ada proses Python lain. Tiga proses `claude` aktif, tetapi tidak ada yang menulis ke worktree W-NAT atau worktree ini. RAM bebas 0,5–1,25 GiB dari 7,85 GiB |
| 2 DC-IQA-01 / L8 | **Akar masalah teridentifikasi dengan bukti langsung (hipotesis kuat, belum diperbaiki).** Deadline recovery 150 ms diukur dengan `time.monotonic()`. Di CPython 3.12/Windows jam ini adalah `GetTickCount64` (resolusi 15,625 ms). Pada 3 dari 3 kegagalan yang terinstrumentasi penuh, `SDK_TIMEOUT` terpicu sebelum 150 ms waktu nyata berlalu (131,6 / 144,8 / 148,8 ms QPC). Worker, IPC, spawn, dan GC tidak lambat |
| 3 Jam (B22) | W32Time `Running`, Automatic (Delayed). Root Dispersion turun ke 0,33 dtk. Offset +0,037…+0,052 dtk (masih < 0,1, tetapi naik). **Temuan baru:** setelah tiap malam tidak dipakai, jam sistem tertinggal ±22 jam lalu di-*step* W32Time. B22 tetap **PASS WITH LIMITATIONS** |
| 4 Drive | `preflight`/`inspect`/`reconcile` lulus. OAuth valid, `folder=verified` (privat, owner saja), reservasi utuh, `free_bytes` tidak berubah. Resume tidak dijalankan |
| 5 B19 | Riwayat M1 GOLD 2016–2026 ada lokal di terminal aktif. Panduan screenshot ada di §6. **Menunggu owner** |
| 6 D-TZ | Bukti independen baru: 4/4 lonjakan FOMC/NFP di minggu beda-DST berada di bar `Europe/Athens`. Rekomendasi ada di §7. **Keputusan owner** |
| 7 Spec broker | Enum spec GOLD direkonsiliasi (swap poin, Rabu 3×, CFD Leverage, margin cocok). Pertanyaan untuk CS XM ada di §8 |
| 8 Kesiapan pilot | **Belum siap.** Sleep 60 menit vs pilot 2 jam, baterai 0%, Windows Update tidak dijeda, RAM sempit, W-NAT gagal pada SHA clone pilot |

## 2. Preflight

- `main` `9c400be` (PR #74, v1.44). PR #75 `owner/execution-20261211` `302ddf8`: open, draft, `mergeable_state=unstable`. Tidak ada PR lain.
- Worktree: checkout bersama di `claude/oa-nat-01-provision-root` (bersih). PR #75 punya worktree `owner-20261211` (bersih, tidak disentuh). Worktree W-NAT `wnat-060ab8428049` di `060ab84` dipakai baca saja, dengan `PYTHONDONTWRITEBYTECODE=1`, `-p no:cacheprovider`, dan `--basetemp` di luar worktree. `git status --porcelain` tetap kosong sesudah semua run.
- Mesin: i7-8565U 4C/8T, RAM 7,85 GiB (bebas 0,49–1,25 GiB, Chrome 1,9–3,3 GiB, VS Code 1,2–1,7 GiB), C: 150 GiB bebas, Wi-Fi profil Public, `github.com:443` OK. MT5 `terminal64` berjalan (±40 MiB) tetapi tidak disentuh sesi ini.
- Sejak sesi sebelumnya tidak ada proses Python lain, jadi kondisi rekursi worker 22:11–22:21 tidak berulang.

## 3. Diagnosis DC-IQA-01 dan L8 (Tugas 2)

### 3.1 Mekanisme di kode (`060ab84`, identik dengan `main` `9c400be`)

- `RECOVERY_TIMEOUT = 0.15` (`xauusd/realtime/market_data/sdk_worker.py:26`). Setiap slot recovery memakai batas ini (`tick_capture.py:299`).
- `SDKWorker.request` menghitung deadline dari `monotonic_ns()` dan memeriksanya dengan `monotonic()` (`sdk_worker.py:192–211`). Balasan yang sudah ada di tangan tetap ditolak bila `monotonic() >= deadline` (`:211`).
- Mode operasional: satu `SDK_TIMEOUT` pada recovery mematikan worker, lalu `RECOVERY_SESSION_LOST` dan collector berhenti (`tick_capture.py:331–334`). Karena itu tes `test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts` praktis menuntut **nol** timeout di seluruh 60–95 slot recovery per run.
- Tes menyuntik baca 130 ms (`IQA_RECOVERY_LATENCY=0.13`), jadi slack nominalnya 20 ms. Itu kira-kira satu tick `GetTickCount64`.
- `time.get_clock_info('monotonic')` di venv W-NAT: `GetTickCount64()`, resolusi 0,015625. `perf_counter`: QPC, 100 ns.

### 3.2 Pengukuran komponen terisolasi (tanpa pytest, tanpa MT5)

Skrip [`diag_worker_latency.py`](owner_evidence_20261211_lanjutan/wnat_diag/diag_worker_latency.py) memakai
`SDKWorker` apa adanya dengan SDK sintetis yang meniru `LatencySDK`. Jam acuannya QPC. Diukur 22:52–22:54,
RAM bebas 0,76 → 0,99 GiB, CPU 36 → 24%, Chrome dan VS Code terbuka, tidak ada Python lain.
[Hasil](owner_evidence_20261211_lanjutan/wnat_diag/hasil_run1.json).

| Komponen | n | min | median | p90 | maks |
|---|---|---|---|---|---|
| Interpreter kosong (`python -c pass`) | 5 | 323 ms | 370 ms | 486 ms | 486 ms |
| Interpreter + `import …sdk_worker` | 5 | 2,47 dtk | 2,91 dtk | 3,72 dtk | 3,72 dtk |
| `process.start()` (spawn + Job Object) | 12 | 12 ms | 17 ms | 42 ms | 112 ms |
| `connect` pertama sesudah start (import anak + factory + IPC) | 12 | 1,57 dtk | 1,91 dtk | 2,28 dtk | 2,59 dtk |
| **Spawn + connect** (batas tes 5 dtk, produksi 10 dtk) | 12 | 1,59 dtk | **1,94 dtk** | 2,30 dtk | **2,64 dtk** |
| `connect` hangat | 12 | 0,8 ms | 1,0 ms | 1,5 ms | 32 ms |
| `close` graceful / terminate | 6 / 6 | 64 / 13 ms | 77 / 15 ms | 200 / 34 ms | 200 / 34 ms |
| IPC pulang-pergi hangat (tanpa latensi baca) | 200 | 0,65 ms | 0,79 ms | 0,95 ms | 1,22 ms |
| Recovery 130 ms, waktu nyata | 200 | 131,0 ms | 131,4 ms | 131,9 ms | 139,3 ms |
| `time.sleep(0.13)` di anak, aktual | 200 | 130,1 ms | 130,4 ms | 130,7 ms | 133,2 ms |
| Overhead di luar sleep | 200 | 0,76 ms | 1,05 ms | 1,37 ms (p99 6,96) | 8,61 ms |
| Recovery dengan batas asli 150 ms | 150 | 150 lulus, **0 `SDK_TIMEOUT`**, maks nyata 142,1 ms | | | |

Restart worker = terminate (±15 ms) + spawn+connect (±1,9 dtk) ≈ 2 dtk. Hampir seluruh biaya spawn berasal
dari import modul di proses anak (spawn Windows, bukan fork). Pengukuran 11 Des di bawah beban (1,78–4,45 dtk)
konsisten dengan angka ini plus kontensi.

Waktu nyata ±131 ms terbaca oleh `monotonic()` sebagai 125 ms (114×), 140 ms (32×), atau 141 ms (54×).
Agar ≥ 150 ms, nilai tick harus 156 ms. Itu terjadi bila waktu nyata > ±140,6 ms, atau lebih rendah bila
pembaruan tick terlambat (§3.3). Jadi slack efektif di Windows ±10 ms, bukan 20 ms.

### 3.3 Tes DC-IQA-01 asli dengan instrumentasi pasif

Plugin [`diagplug.py`](owner_evidence_20261211_lanjutan/wnat_diag/diagplug.py) membungkus `SDKWorker.request`,
`_start`, `_receive` (waktu balasan tiba di thread pembaca), `_failed`, dan `close` dengan stempel QPC, serta
mencatat jeda GC. Argumen, timeout, hasil, dan exception diteruskan tanpa perubahan. Batch 1 (r1–r5) hanya
memakai pembungkus `request`/`_start`. Batch 2 (r6–r10) menambah `_receive`/`_failed`/`close`. Jumlah run
ditetapkan di awal (2 × 5), tidak diulang sampai lulus.
[Kondisi mesin per run](owner_evidence_20261211_lanjutan/wnat_diag/kondisi.txt) ·
[analisis batch 1](owner_evidence_20261211_lanjutan/wnat_diag/analisa_batch1.txt) ·
[batch 2](owner_evidence_20261211_lanjutan/wnat_diag/analisa_batch2.txt) · [run mentah](owner_evidence_20261211_lanjutan/wnat_diag/runs/).

| Run | Hasil | Slot recovery | Waktu nyata recovery lulus (p50 / maks) | Kegagalan |
|---|---|---|---|---|
| r1 22:55 | **gagal** | 63 | 131,8 / 142,5 ms | slot #62 `SDK_TIMEOUT`. Total nyata 181,2 ms termasuk teardown. Log: anak selesai di tick 141 ms, deadline di tick 157 ms |
| r2–r5 | lulus | 94–95 | 131,7–131,9 / 132,6–139,7 ms | — (slot terakhir `SDK_STOPPING` saat tes berhenti, wajar) |
| r6 22:58 | **gagal** | 15 | 131,5 / 133,4 ms | balasan tiba **144,5 ms**, deadline terpicu **144,8 ms** |
| r7 22:58 | **gagal** | 77 | 131,4 / 137,2 ms | balasan tiba **131,3 ms**, tetapi baru dikonsumsi saat deadline **148,8 ms** (tertahan 17,5 ms di induk) |
| r8, r9 | lulus | 91, 92 | 131,4 / 132,6–138,7 ms | — |
| r10 23:00 | **gagal** | 36 | 131,4 / 131,8 ms | balasan tiba **131,2 ms**, deadline terpicu **131,6 ms** |

Kondisi: tidak ada Python lain, RAM bebas 0,85–1,25 GiB, CPU 8–36%. Run gagal dan lulus terjadi di kondisi
yang sama. Total **4/10 run gagal, 4 `SDK_TIMEOUT` dari ±750 slot recovery (±0,5% per slot)**. Spawn hanya
sekali per tes (`connect` 1,45–1,71 dtk), dan semua kegagalan terjadi pada worker yang sudah hangat. GC: 16
koleksi per run, tanpa generasi 2, maks 1,9 ms, dan tidak ada yang tumpang tindih dengan slot yang gagal.

[Galat `monotonic` − QPC](owner_evidence_20261211_lanjutan/wnat_diag/galat_monotonic_vs_qpc.txt) pada 741 slot
yang lulus: −9,0…+9,7 ms. Pada r10 galatnya ≥ 18,4 ms, lebih dari satu tick. Artinya pembaruan `GetTickCount64`
di laptop ini kadang terlambat lalu mengejar.

### 3.4 Hipotesis akar masalah

1. **Utama (bukti langsung): pengukuran deadline beresolusi kasar.** Batas 150 ms diperiksa dengan jam
   bertick 15,625 ms yang galatnya teramati sampai ≥ 18 ms. Pada r6, r7, dan r10 deadline terpicu pada
   131,6–148,8 ms waktu nyata, di bawah kontrak 150 ms. Pada r10 dan r6 balasan sudah ada di induk sebelum
   deadline terpicu. Round-trip nyata 131–139 ms. Worker tidak lambat. Kegagalan ini adalah *false timeout*
   dari jam, dengan slack tes 20 ms yang setara ±1 tick.
2. **Penyumbang: jitter penjadwalan Windows.** Pada r7 balasan tertahan 17,5 ms di induk sebelum thread
   utama memakainya. Teardown worker kadang sampai 56 ms (tidak memengaruhi verdict). Pada r1 instrumentasi
   belum cukup untuk memisahkan jeda nyata dari galat jam.
3. **Disingkirkan:** latensi spawn/import (sekali per tes, jauh di bawah 10 dtk), IPC (< 1,3 ms hangat),
   akurasi sleep di anak (overshoot ≤ 3,2 ms), GC (tidak ada gen2, tidak tumpang tindih), dan tekanan RAM
   sebagai sebab utama (gagal dan lulus pada RAM bebas yang sama).
4. **Ketidakpastian:** batch 1 gagal 1/5, batch 2 gagal 3/5. Sampel kecil. Pembungkus `_receive` di batch 2
   menambah overhead tingkat mikrodetik. Pengaruhnya tidak bisa disingkirkan sepenuhnya, tetapi r1 gagal
   tanpa pembungkus itu, dan run resmi 11 Des juga gagal tanpa instrumentasi apa pun.

### 3.5 Harness atau produksi?

- **Perilaku produksi.** Jam dan konstanta yang sama dipakai collector produksi. Di Windows/Python 3.12, baca
  recovery MT5 yang nyata ±125–140 ms bisa dinyatakan `SDK_TIMEOUT`, dan satu kejadian menghentikan sesi
  (`RECOVERY_SESSION_LOST`). Ini fail-closed (aman), tetapi menurunkan ketersediaan. Seberapa dekat baca
  recovery MT5 asli ke 130 ms belum diketahui. Hanya pilot (`tick_density`, log `sdk_latency`) yang bisa
  menjawabnya.
- **Khas harness.** Latensi 130 ms (87% batas) adalah stres yang disengaja. Batas `connect` 5 dtk di tes
  W-NAT-08 lebih ketat daripada 10 dtk produksi. Spawn+connect 1,6–2,6 dtk (tanpa beban) sampai 4,45 dtk
  (beban 11 Des) membuat tes 5 dtk rentan di mesin ini, tetapi produksi punya margin ±2×. pytest sendiri
  hampir tidak menambah waktu: waktu nyata recovery di pytest dan di skrip terisolasi sama (±131 ms).

### 3.6 Pertanyaan untuk engineering (tidak dikerjakan di laptop, tidak ada ambang yang diubah)

- Mengganti sumber waktu deadline ke QPC (`perf_counter_ns`), atau memakai Python yang `monotonic()`-nya
  berbasis QPC (catatan rilis Python 3.13; belum diverifikasi di laptop ini), **menggeser deadline efektif
  Windows dari ±131–150 ms menjadi tepat 150 ms.** Secara nyata itu *pelonggaran* ±10 ms, jadi keputusan
  keselamatan yang butuh review, bukan perbaikan kosmetik.
- Alternatifnya, nyatakan kontrak deadline termasuk resolusi jam (misalnya batas efektif = 150 ms − 1 tick
  di Windows), lalu sesuaikan desain recovery. Mengubah tes agar lulus tanpa keputusan kontrak **tidak** dapat
  diterima.
- Tambahkan tes sintetis yang menyuntik jam bertick kasar (15,625 ms, dengan lompatan 2 tick) agar perilaku
  ini terkunci di CI Linux juga. CI Linux tidak pernah melihat masalah ini karena `monotonic` di sana beresolusi
  ns, pola yang sama dengan OA-NAT-01/02 (lingkungan tes lebih "bersih" daripada laptop).
- Apakah satu false timeout pada recovery memang harus menghentikan sesi (desain fail-closed saat ini), atau
  cukup menunda slot? Ini keputusan desain, bukan untuk ditafsirkan di sini.

**Status: L8 tetap FAILED, DC-IQA-01 tetap OPEN.** Diagnosis ini bukan PASS. Yang berubah: penyebabnya kini
terukur dan dapat ditindaklanjuti.

## 4. Jam Windows (Tugas 3)

[Bukti](owner_evidence_20261211_lanjutan/jam/jam_20261211_lanjutan.txt).

| Butir | Hasil 23:01–23:06 WIB |
|---|---|
| Layanan | `Running`. `sc qc`: `AUTO_START (DELAYED)`, LocalService. Trigger: *domain joined* dan satu custom event |
| Sumber | `pool.ntp.org`, Stratum 3, State Sync, Last Sync 22:55:09, Last Sync Error 0, poll 2.048 dtk |
| Root Dispersion | **0,33 dtk** (1,82 pukul 22:22; 7,79 pukul 21:47) |
| Offset `time.windows.com` | +0,037 … +0,052 dtk (5 sampel) |
| Offset `pool.ntp.org` | +0,042 … +0,046 dtk (4 sampel, 1 timeout 0x800705B4) |

- Offset masih < ±0,1 dtk, tetapi **naik**: +0,016…+0,041 (21:47–22:22) → +0,037…+0,052 (23:01–23:06),
  sekitar +0,02 dtk/jam walau W32Time aktif. Margin terhadap 0,1 dtk tinggal ±0,05 dtk. Jangan menganggapnya stabil.
- **Persistensi setelah reboot:** Event Log mencatat cold boot 10 Des 23:08 (`boot type 0x0`). Sesudahnya
  W32Time berjalan dan menerima data valid dari `time.windows.com` pukul 23:11:57 tanpa campur tangan. Itu satu
  observasi persistensi. Status `Stopped` yang ditemukan 11 Des 21:28 terjadi *setelah* W32Time men-*step*
  jam pukul 21:22:05, dan sebabnya tidak tercatat di Event Log.
- **Temuan baru: jam tertinggal ±22 jam setelah tiap malam.** Event `Time-Service 52` mencatat *step*
  81.526 dtk (9 Des 21:27), 78.145 dtk (10 Des 21:25), dan 79.808 dtk (11 Des 21:22). Contohnya "changed to
  2026-12-11T14:22:05Z from 2026-12-10T16:11:57Z". Pada jeda 10 Des 23:11 → 11 Des 21:22 tidak ada event
  shutdown, boot, atau sleep (Kernel-Power 42/107/506/507, Kernel-General 12/13). Jadi jam sistem **tidak
  maju** selama laptop tidak dipakai. Baterai terbaca `EstimatedChargeRemaining 0` (`BatteryStatus 2`, di AC).
  Penyebab perangkat keras (RTC/CMOS, status daya) belum bisa ditetapkan tanpa keterangan owner.
- **Dampak:** setiap kali laptop "bangun", ada jendela waktu (detik sampai menit, sampai W32Time sinkron)
  ketika jam salah ±22 jam. Collector pilot memakai atestasi UTC eksternal dua provider, jadi skew sebesar itu
  seharusnya berakhir fail-closed. Tetapi pilot **tidak boleh** dimulai sebelum W32Time terbukti sinkron pada
  hari itu.
- **Reboot uji tidak dijalankan.** Bukti reboot 10 Des sudah ada. Reboot terkontrol hanya berguna untuk
  menjelaskan status `Stopped`, dan butuh izin owner (§10).

**B22: tetap PASS WITH LIMITATIONS.** Tidak ditutup. Sisa yang terbuka: offset naik, sebab `Stopped`, dan jam
yang tidak maju saat laptop idle.

## 5. Google Drive read-only (Tugas 4)

[Bukti](owner_evidence_20261211_lanjutan/drive/kode_keluaran_readonly.txt). Worktree `DriveOAuth-main060ab84`
(`060ab84`, bersih).

| Perintah | Hasil |
|---|---|
| `preflight` | `OFFLINE_PREFLIGHT_OK`, exit 0 |
| `inspect` | `READ_ONLY_OK free_bytes=418960240761 folder=verified`, exit 0 |
| `reconcile` | `READ_ONLY_RECONCILED`, exit 0 |

- OAuth masih valid (token di-refresh diam-diam lewat jalur normal). Identitas email+`permissionId` cocok.
- `folder=verified` berarti `verify_private()` lulus: `shared=false`, bukan shared drive, owner yang dipin, dan
  tepat **satu** izin `user/owner`. Ini padanan API untuk *General access: Restricted*. Tangkapan layar visual
  Drive tetap belum ada.
- Reservasi dibaca ulang utuh. Tidak ada objek fixture yang terpublikasi dan tidak ada duplikat. `free_bytes`
  sama persis dengan nilai sesudah reservasi kemarin, jadi tidak ada perubahan di Drive.
- Tidak ada upload, resume, interrupt, atau provision. Token mode Testing diperkirakan kedaluwarsa ±17 Des.

### 5.1 Checklist native resume dan restore (setelah OA-NAT-02 diperbaiki dan direview)

Prasyarat: perbaikan OA-NAT-02 sudah merge, review independen (sesi lain) lulus termasuk ambang mutasi
OA-IQA-01, dan owner memberi izin tertulis untuk `RESUME_SYNTHETIC` dan restore.

1. Worktree baru pada SHA yang direview (`git worktree add … <sha>`), venv baru, `pip check` bersih.
2. `preflight`, lalu `inspect` → harus `folder=verified`, dengan `free_bytes` ≈ 418.960.240.761 (atau sedikit berubah bila ada berkas lain).
3. `reconcile` → `READ_ONLY_RECONCILED`. Bila gagal: berhenti dan jangan coba `upload`.
4. `resume --approve RESUME_SYNTHETIC` (**bukan** `upload`). Jendela lama punya `reservation_id`. Catat kode keluaran saja.
5. `inspect` + `reconcile` lagi. Fixture 0 B, 1 B, dan 25 MiB harus tercatat dengan versi yang cocok.
6. Restore ke direktori **baru** di luar folder privat: tujuan harus belum ada (tolak bila sudah ada).
   Unduh, lalu bandingkan SHA-256 dengan manifest lokal. Perintah `restore` belum ada di `drive_diagnostic`
   (handoff v1.45 §10.4). Jangan improvisasi pengunduh. Tunggu perintah yang direview.
7. Catat: SHA kode, kode keluaran, ukuran, dan kecocokan SHA-256. Jangan catat token, ID, atau URL sesi.
8. B7 tetap **NOT ESTABLISHED** sesudahnya: satu akun Google bukan backup independen.

## 6. Bukti historis B19 (Tugas 5): menunggu owner

Riwayat M1 lokal terminal aktif (`XMGlobal-MT5 2`, folder `D0E8…`) berisi `2016.hcc`–`2026.hcc`, termasuk
`2021.hcc` (20,3 MiB) dan `2026.hcc` (19,1 MiB). Kedua candle dibentuk dari bar yang sudah ada, jadi **tidak
perlu unduhan**. Sesi ini tidak membuka chart. Screenshot memerlukan owner.

Panduan (±5 menit):
1. Di MT5 demo `XMGlobal-MT5 2`: *File → New Chart → GOLD*, lalu timeframe **M15**.
2. Matikan *Auto Scroll* (tombol panah hijau di toolbar chart) agar chart tidak melompat ke kanan.
3. Klik chart, ketik `2026.01.29 17:15` lalu Enter (kotak navigasi cepat di kiri bawah chart). Chart bergeser ke bar itu.
4. Buka *Data Window* (Ctrl+D), arahkan kursor ke candle 17:15 sampai jam dan OHLC tampil, lalu ambil
   screenshot jendela chart dan Data Window (Win+Shift+S, atau klik kanan chart → *Save As Picture*).
5. Ulangi untuk `2021.08.09 01:45`.
6. Simpan di `%USERPROFILE%\xauusd_evidence\b19\` (di luar repo). Sebelum dikirim, potong bagian yang
   menampilkan nomor akun.

**Jangan:** membuka Strategy Tester, menekan *Request* di *View → Symbols → Bars/Ticks*, menggulir jauh ke
masa lalu, atau mengubah *Max bars in chart*. Bila chart kosong atau muncul "waiting for update" di tanggal
itu, **berhenti** dan laporkan. Itu tanda data belum lokal.

Bar 29 Jan 2026 berada di holdout terkunci. Screenshot ini hanya verifikasi visual oleh owner, dan data repo
tidak diubah.

## 7. Rekonsiliasi D-TZ (Tugas 6): rekomendasi untuk keputusan owner

### 7.1 Bukti

| # | Bukti | Kelas | Mendukung |
|---|---|---|---|
| 1 | `cekdata` 2020–2022: Athens 1 minggu meleset, `NY+7` 11 minggu. Selisih 10 = jumlah minggu beda-DST AS/Eropa 2020–2022 | *owner-reported* (v1.28), dicek pola oleh Q1/Q4 | Athens |
| 2 | `cekdata` 2023–2026: Athens 0 minggu meleset (sebelum kandidat `NY+7` ada) | *owner-reported* | Athens (lemah) |
| 3 | **Baru:** penjajaran lonjakan FOMC/NFP di bar M1 (tabel di bawah) | *diamati di sesi ini*, data development, [skrip dan hasil](owner_evidence_20261211_lanjutan/dtz/hasil_penjajaran.txt) | **Athens, 4/4** |
| 4 | Jam server UTC+2 di Desember | v1.45 | Netral (kedua zona UTC+2 di Desember) |

Sumber bukti 3: `data/XAUUSD_M1_2020_2022.csv` (export MT5 owner, tidak di-commit), SHA-256
`a5d935ee118f752645eaba647e347f98c6a5a9c0514e59d23b6b8548eee625a2`, 2020-01-02 s.d. 2022-12-30, tanpa baris
holdout. Hanya baris pada tanggal peristiwa yang dibaca. Range = high − low bar M1 (USD).

| Peristiwa (jam NY) | Beda-DST | Bar Athens | Range | Bar `NY+7` | Range | Median jendela |
|---|---|---|---|---|---|---|
| FOMC 17 Mar 2021 14:00 | ya | 20:00 | **7,36** | 21:00 | 0,72 | 1,30 |
| FOMC 16 Mar 2022 14:00 | ya | 20:00 | **7,71** (20:01: 7,86) | 21:00 | 2,55 | 2,02 |
| FOMC 3 Nov 2021 14:00 | ya | 20:00 | **8,86** | 21:00 | 1,08 | 1,18 |
| NFP 5 Nov 2021 08:30 | ya | 14:30 | **5,48** | 15:30 | 1,93 | 1,51 |
| Kontrol FOMC 15 Des 2021 | tidak | 21:00 | 9,76 | 21:00 | 9,76 | 1,72 |
| Kontrol NFP 3 Des 2021 | tidak | 15:30 | 8,37 | 15:30 | 8,37 | 1,92 |

Di keempat minggu beda-DST, bar terbesar di jendela adalah bar yang diprediksi Athens, dan bar `NY+7`
mendekati median. Kontrol menunjukkan metode ini menangkap rilis pada jam yang benar. Ini cek penjajaran
waktu, bukan pembacaan arah pasar.

### 7.2 Dampak DST bila salah pilih

Minggu beda-DST per tahun: Maret (Minggu ke-2 sampai Minggu terakhir, 2–3 minggu) dan akhir Okt–awal Nov
(±1 minggu), jadi ±3–4 minggu/tahun. Di minggu itu zona yang salah menggeser **semua** bar 1 jam di UTC.
Akibatnya filter sesi WIB, batas candle H4/H1, dan jendela blackout berita TRADING_PLAN §7 ikut bergeser.
Blackout ±15 menit yang bergeser 60 menit **sepenuhnya melewatkan** rilisnya. Q1-F2 mencatat bahwa `cekdata`
tetap memberi BOLEH LANJUT dalam kasus itu.

### 7.3 Anomali yang tersisa

- Satu minggu meleset tambahan di kedua zona pada 2020–2022 belum dijelaskan.
- Data 2023–2026 belum diuji ulang dengan kandidat `NY+7`. Data itu menyentuh holdout, jadi butuh izin
  dan partisi terpisah. Bukti 3 berlaku untuk export 2020–2022 dengan hash di atas, bukan otomatis untuk
  export lain.
- Apakah XM mengubah konvensi jam server sesudah 2022 tidak diketahui. Pertanyaan ke CS ada di §8.

### 7.4 Rekomendasi

**Tetapkan `--source-tz Europe/Athens` untuk export XM `GOLD` di jendela development 2020–2022**
(hash di atas), berdasarkan bukti 1 dan 3 yang saling independen. Untuk 2023 ke atas, berlakukan zona yang
sama **secara kondisional**: dicek ulang lewat `cekdata` tanpa `--source-tz` pada partisi yang diizinkan
saat L5/Phase 04 dibuka. Keputusan ini milik owner dan harus tertulis. Konfigurasi tidak diubah di sesi ini.

## 8. Spesifikasi broker (Tugas 7)

[Rekonsiliasi](owner_evidence_20261211_lanjutan/mt5/rekonsiliasi_spec_gold.txt) dari ekspor 11 Des (tanpa
koneksi MT5 baru):

| Butir | Nilai | Tafsir |
|---|---|---|
| `trade_calc_mode` 4 | CFD Leverage | margin = lot × 100 × harga / 1000 = USD 3,72 per 0,01 lot (cocok) |
| Kontrak, tick | 100 oz; tick 0,01 = USD 1/lot | USD 0,01 per tick per 0,01 lot |
| Volume | min 0,01, step 0,001, maks 50 | Repo memakai step 0,01 (`engine.py:32`, `brief.py:41`). Lebih kasar = lebih konservatif, tidak diubah |
| `swap_mode` 1 | **poin per lot** | long −74,75 → **−USD 0,75 per 0,01 lot/malam**; short +16,53 → +USD 0,17 |
| `swap_rollover3days` 3 | **Rabu 3×** | long 0,01 lot hari Rabu −USD 2,24 |
| Komisi, slippage | tidak tersedia lewat API | tetap `null` |

**Pertanyaan singkat untuk customer service XM** (owner yang mengirim; jangan buka akun baru):
1. Untuk akun **Standard MT5**, apakah ada komisi per lot untuk `GOLD`, atau biaya hanya dari spread?
2. Apakah akun **Micro** tersedia untuk **MT5** di wilayah saya? Bila ya: nama simbol emas, contract size, lot minimum, dan step.
3. Swap `GOLD`: apakah satuannya poin per lot, berapa nilai long/short saat ini, dan apakah triple swap jatuh pada **Rabu**?
4. Apakah jam server MT5 mengikuti **DST Eropa** (GMT+2 musim dingin / GMT+3 musim panas), dan apakah konvensi ini sama sejak 2020?
5. Kebijakan eksekusi `GOLD` (market execution): ada slippage atau requote? Ada perubahan stop level di sekitar rollover atau rilis berita?

## 9. Kesiapan laptop untuk pilot (Tugas 8): belum siap

[Bukti](owner_evidence_20261211_lanjutan/pilot/kesiapan_pilot.txt). Hanya pemeriksaan baca.

| Butir | Status | Catatan |
|---|---|---|
| Clone pilot `%USERPROFILE%\QuantLab\Xauusd` | Ada, `060ab84`, bersih, venv ada | W-NAT **gagal** pada SHA ini (L8). Harus dipatok ulang ke SHA yang lulus |
| Folder privat `QuantLabPrivate\pilot05c` / `persetujuan-pilot.txt` | **Belum ada** | Dibuat hanya pada hari pilot setelah izin tertulis |
| Disk | C: 150 GiB bebas | Budget journal runbook 350/700/1.178 MiB. Tick GOLD terkompresi MT5 ±1,3–1,9 MiB/hari bursa, cache MT5 2,2 + 0,45 GiB dan hanya tumbuh bila ada request historis. Ruang bukan kendala |
| Proteksi trade API | Terakhir `tradeapi_disabled=True` (11 Des 14:58 UTC) | Tidak dibaca ulang (tidak ada koneksi MT5 di sesi ini). Cek ulang pada hari pilot |
| Akun | DEMO (v1.45) | Cek ulang `trade_mode=0` pada hari pilot |
| **Sleep** | **Balanced: sleep setelah 60 menit idle (AC/DC), hibernate 3 jam** | Collector tidak mencegah sleep (tidak ada `SetThreadExecutionState` di repo). Runbook §1 mewajibkan tanpa sleep, jadi **harus diubah owner pada hari pilot** |
| **Baterai** | **0%** (di AC) | Tidak ada cadangan bila listrik padam. Ditambah temuan jam §4, ini risiko pilot |
| Windows Update | Tidak dijeda; active hours 14:00–08:00 | Jeda update pada hari pilot (runbook §1) |
| RAM | Bebas 0,49–1,25 GiB | Tutup Chrome dan VS Code. Jangan ada sesi Claude atau pytest lain |
| Jaringan | Wi-Fi Public, internet OK, `github.com:443` OK | |
| Jam | §4 | Cek W32Time dan stripchart tepat sebelum mulai |

Pilot tetap **NO-GO** (L8 FAILED, DC-IQA-01 OPEN, izin tertulis B9 belum ada).

## 10. Pertanyaan dan keputusan owner (dikelompokkan)

**Aksi owner yang tidak butuh Claude:**
1. Ambil dua screenshot B19 sesuai §6 dan simpan di luar repo.
2. Kirim lima pertanyaan §8 ke CS XM dan simpan jawabannya secara tertulis.

**Keputusan tertulis:**
3. **D-TZ:** setujui atau tolak rekomendasi §7.4 (`Europe/Athens` untuk export 2020–2022 hash `a5d935ee…`; kondisional untuk 2023+).
4. **Reboot uji W32Time:** perlu atau tidak? (Opsional. Satu bukti reboot sudah ada. Reboot terkontrol hanya untuk menjelaskan status `Stopped`.)

**Informasi untuk diagnosis jam:**
5. Apa yang biasanya dilakukan dengan laptop di malam hari: shutdown, tutup lid, atau cabut charger? Apakah baterainya memang sudah mati?

**Untuk hari pilot (belum sekarang):**
6. Setuju mengubah sleep AC menjadi *Never* selama jendela pilot (`powercfg /change standby-timeout-ac 0`, dikembalikan ke 60 sesudahnya) dan menjeda Windows Update?

## 11. Handoff

- **Engineering (Claude Cloud):** §3.6. Lampirkan `wnat_diag/` sebagai bukti. Tidak ada perubahan ambang tanpa review.
- **Review independen:** status OA-NAT-01/02 tidak berubah (v1.45 §10.1).
- **ChatGPT:** review laporan ini dan buat draft PR dari `owner/execution-20261211-lanjutan`. Branch ini memuat commit PR #75, jadi base yang wajar adalah `owner/execution-20261211`, atau `main` setelah #75 merge.

Gate tidak berubah: Phase 04 BLOCKED / NOT AUTHORIZED, pilot NO-GO, backup NOT ESTABLISHED, profitabilitas UNKNOWN.
