# Laporan eksekusi tugas owner — laptop Windows, 9 Desember 2026

**Pelaksana:** owner, dipandu Claude Code di laptop owner. **Dasar:** [lembar tugas laptop v1.26](XAUUSD_OWNER_LAPTOP_TASKS_V126.md),
[kesiapan historis](XAUUSD_HISTORICAL_VALIDATION_READINESS.md). **Basis `main`:** `0c36cda` (PR #48).

Laporan ini mencatat bukti apa adanya. Tidak ada order, posisi, deposit, sinyal actionable, backtest, atau Phase 04 yang
dijalankan. Data mentah, kredensial, login, email, SID, dan ID Drive tidak dimuat di sini dan tidak di-commit.
Profitabilitas tetap **UNKNOWN**.

## 1. Tanggal dan environment

| Item | Nilai |
|---|---|
| Waktu | 9 Des 2026, ±21:30–23:30 WIB |
| OS | Windows 11 Home Single Language 10.0.26300, Intel i7-8565U, RAM 8 GB, C: 475 GB (±144 GB bebas di akhir sesi) |
| Python | 3.12.10 x64, venv repo `.venv` (pandas 3.1.2, numpy 2.5.5, MetaTrader5 5.0.6231, PyYAML 6.0.3) |
| Node | 22.23.4 |
| PowerShell | 5.1 (runbook OAuth menyebut PowerShell 7; langkah ACL dan preflight berjalan normal di 5.1) |
| MT5 | `C:\Program Files\MetaTrader 5`, build 6380. Ada instalasi kedua `C:\Program Files\XM Global MT5` (tidak dipakai) |
| Akun MT5 | XM **demo**, USD, leverage 1:1000, **hedging** (sejak login 22:09), saldo demo 10.000, 0 posisi, 0 order, `trade_allowed=False` |
| Jaringan | Zscaler di laptop memutus koneksi terminal ke server XM (IPC Python timeout). Setelah Zscaler dimatikan: terhubung, ping ±196 ms (Access Server SG) |

## 2. Branch dan commit

| Ref | SHA | Isi |
|---|---|---|
| `main` | `0c36cda` | Basis sesi (sampai PR #48). PR #41 `ff38fa3`, #42 `43fdfc5`, #43 `68d9377` terbukti merged dari riwayat git |
| PR [#52](https://github.com/2013tib-droid/Xauusd/pull/52) `owner/cekdata-revisi` | head `751c599` | `b679471` revisi cekdata persis versi owner (basis `0be4f8e`) + `751c599` merge `main` v1.26 |
| Worktree OAuth | `1664e26` | Keputusan owner K3 (lihat §11) |
| Branch laporan ini | `owner/laporan-eksekusi-20261209` | Dokumen saja |

## 3. Status tugas

| # | Tugas | Status | Ringkas |
|---|---|---|---|
| 1 | Sinkronisasi repo | **PASS** | Perubahan lokal diamankan (patch + stash), `main` fast-forward ke `0c36cda`, tanpa menimpa apa pun. Environment tidak dipasang ulang |
| 2 | Publikasi revisi cekdata | **PR CREATED — PENDING CI & REVIEW** | PR #52, head `751c599`. Belum di-merge |
| 3 | Candle 29 Jan 2026 17:15 | **PARTIAL** | OHLC, tick, spread, dan sumber kedua lengkap; kemungkinan besar volatilitas riil. Screenshot chart belum diambil owner |
| 4 | Cakupan data MT5 | **PARTIAL** | Bar M1/M15 2020–2022 diakuisisi (izin K2). Tick 2020–2021 tampaknya tidak tersedia di server. M5 tidak diukur. Dua insiden gate (§10) |
| 5 | Spesifikasi Standard | **PASS (dengan catatan)** | Semua angka owner cocok. Simbol di akun ini `GOLD`, bukan `GOLD.i#`; label jenis akun tidak terbaca lewat API |
| 6 | Akun Micro | **PARTIAL — MICRO DEMO NOT AVAILABLE IN OWNER PORTAL** | Keputusan owner K5. Spesifikasi Micro tetap skenario riset, belum qualified |
| 7 | Google Drive OAuth | **PARTIAL** | Langkah 1 (persiapan lokal + `OFFLINE_PREFLIGHT_OK`) selesai. Langkah 2–4 NOT EXECUTED, dijadwalkan besok |
| 8 | Native Windows + MT5 | **PARTIAL** | MT5 terhubung; **jam tidak tersinkron (+0,93 s)**; 33 tes realtime gagal di Windows. Collector belum siap. Pilot tidak dijalankan |
| 9 | Kesiapan backtest diagnostik | **BLOCKED** | Data development kini ada, tetapi menunggu otorisasi owner, D-TZ, dan merge PR #52. Backtest tidak dijalankan |

## 4. Bukti per tugas

### Tugas 1
- `git status` awal: 4 berkas termodifikasi (`docs/DATA.md`, `tests/mt5_palsu.py`, `tests/test_cekdata.py`, `xauusd/cekdata.py`) di `main` `0be4f8e`, 50+ commit di belakang `origin/main`.
- Cadangan: patch lokal di luar repo dan `stash@{0}`. Fast-forward ke `0c36cda`. Satu konflik (baris import `cekdata.py`), diselesaikan di commit terpisah.
- `gh` CLI tidak terpasang. Status PR diambil dari commit merge di riwayat git; PR dibuat owner lewat web.

### Tugas 2
- Revisi: cek kedua zona waktu "Asia paling sepi" diganti "jam paling ramai jatuh di 08:00–10:59 New York".
- Bukti pada export M15 owner 2023–2026: heuristik lama memberi `[✗] Asia BUKAN sesi paling sepi` → JANGAN LANJUT; revisi memberi
  puncak 09:00 NY → BOLEH LANJUT.
- Tes (Windows): commit `b679471` di basis lama `test_cekdata.py` + `test_no_lookahead.py` **54 passed**; commit `751c599`
  `test_cekdata.py` + `test_diagnostik.py` + `test_no_lookahead.py` **68 passed**; `node web/tests/parity.mjs` cocok (9 kasus,
  420 trade, 30000 bar); `check_dataset_commit.py` exit 0; `check_secrets_tracked.py` `SECRET_TRACKED_OK`.
- Suite penuh `tests/` di Windows: 918 passed, 33 failed, 17 collection errors. Semua kegagalan di `tests/realtime/` (lihat Tugas 8)
  dan error koleksi karena `fcntl` (khusus Linux) dan `fastapi` belum terpasang. Tidak ada yang mengimpor `cekdata`.

### Tugas 3 — lihat §7

### Tugas 4 — lihat §6

### Tugas 5 — lihat §5
Bukti: `mt5_symbol_spec_GOLD.json` (sha256 `545cbe714ab04af9314b887a77707996da835f7cd04742f4e02405b38b967634`),
`SPEC_EXPORTED symbol=GOLD mode=DEMO checks=OK`, plus probe baca-saja untuk mode eksekusi, filling, dan mode akun. Bukti disimpan
lokal di `%USERPROFILE%\xauusd_evidence\akun_netting_20261209\` (nama folder dibuat sebelum terbukti akunnya hedging).

### Tugas 6
Portal XM owner hanya menawarkan demo Standard dan Ultra Low Standard. Tidak ada akun tambahan yang dibuat. Tidak ada akun real atau deposit.

### Tugas 7 — lihat §8

### Tugas 8 — lihat §9

### Tugas 9
- `xauusd.run` mendukung `--until` (`DEVELOPMENT_END = "2023-01-01"`); `xauusd.diagnostik` menolak `--until` sesudah 2023-01-01.
- Export M15 lama (2023-01-03 → 2026-12-08) tidak punya bar development sama sekali. Sesudah akuisisi K2, `data/XAUUSD_M15_2020_2022.csv`
  tersedia dan `cekdata` memberi **BOLEH LANJUT**.
- Persetujuan K2 secara tegas **bukan** izin backtest. Prasyarat tersisa: otorisasi tertulis backtest diagnostik (L5), keputusan
  zona D-TZ, review/merge PR #52.

## 5. Spesifikasi Standard vs Micro

| Parameter | Catatan owner (Ultra Low Standard) | Export MT5 aktual (akun demo ini) | Status |
|---|---|---|---|
| Simbol | `GOLD.i#` | **`GOLD`** (juga `GOLD24-7`; `GOLD.i#` tidak ada) | **BEDA NAMA** |
| Jenis akun | Ultra Low Standard | Tidak terbaca lewat API | NOT VERIFIED |
| Leverage | 1:1000 | 1000 | Cocok |
| Contract size | 100 | 100 | Cocok |
| Min / max lot | 0.01 / 50 | 0.01 / 50 | Cocok |
| Volume step | 0.001 | 0.001 | Cocok |
| Tick size / tick value | 0.01 / USD 1 | 0.01 / 1.0 (profit dan loss) | Cocok |
| Spread | Floating | `spread_float=true`; 55 point saat export; median export 29–33 point | Cocok |
| Stops level / freeze | 0 | 0 / 0 | Cocok |
| Eksekusi | Market | `MARKET` | Cocok |
| Filling | IOC | IOC (FOK tidak) | Cocok |
| Margin per lot | buy 375,48 / sell 375,46 | buy 380,91 / sell 380,86 pada ask 3809,13 / bid 3808,58 | Cocok dengan model kontrak × harga ÷ leverage (angka owner ≈ harga 3755) |
| Margin call / stop-out | — | 50% / 20% (mode persen) | Terbaca |
| Swap | — | long −74,75 / short +16,53 (mode poin), triple hari Rabu | Terbaca |
| Mode akun | — | hedging (`RETAIL_HEDGING`) | Terbaca |
| Komisi, slippage | — | Tidak tersedia lewat API | Harus dari dokumen broker (C1). Spec tetap `qualified: false` |

**Micro:** tidak tersedia di portal owner (K5). Angka sementara (kontrak 1 oz, min 0,1 lot, step 0,01, max 100, MC 50%, SO 20%)
tetap **belum terverifikasi dan belum qualified**. Alat `xauusd.smallcap.kelayakan` menolak menghitungnya (`TIDAK DAPAT DIHITUNG`).

**Kelayakan modal USD 100** (aritmetika spec, bukan backtest; biaya pulang-pergi diasumsikan 0,30 USD/oz):

| Risiko | Risiko (USD) | Standard terverifikasi: SL maksimum pada lot minimum | Micro sementara, belum terverifikasi: SL maksimum | Standard SL 12 | Standard SL 21 |
|---|---|---|---|---|---|
| 0,5% | 0,50 | 0,20 USD/oz | 4,70 | SKIP (modal min 2.460) | SKIP (4.260) |
| 1% | 1,00 | 0,70 | 9,70 | SKIP (1.230) | SKIP (2.130) |
| 2% | 2,00 | 1,70 | 19,70 | SKIP (615) | SKIP (1.065) |
| 3% | 3,00 | 2,70 | 29,70 | SKIP (410) | SKIP (710) |
| 5% | 5,00 | 4,70 | 49,70 | SKIP (246) | SKIP (426) |
| 7% | 7,00 | 6,70 | 69,70 | SKIP (175,71) | SKIP (304,29) |

Rumus: SL maksimum = modal × risiko ÷ (lot minimum × kontrak) − biaya. SL minimum di Standard praktis dibatasi spread (stops level 0);
lot maksimum dari margin pada modal 100 ≈ 0,26 lot. **Kesimpulan (TRADING_PLAN §3.2): dengan modal USD 100, akun Standard tidak
menampung setup dengan stop 12–21 USD/oz di skenario risiko mana pun, termasuk 7%.** Risiko 5–7% hanya skenario riset.

## 6. Cakupan data historis aktual (GOLD, server XMGlobal-MT5 2)

| Data | Rentang aktual | Sumber bukti | Catatan |
|---|---|---|---|
| M15 export lama owner | 2023-01-03 01:00 → 2026-12-08 17:15 jam server, 92.934 bar | `cekdata` | Dibatasi `Max bars in chart` = 100.000 (≈ 4 tahun M15) |
| M15 baru | 2020-01-02 09:00 → 2022-12-30 23:45, **70.905 bar**, sha256 `335d2db9ca2f2c432e2843437f8b93192ebe9b887143ab823ecf611bbd481943` | Akuisisi K2 | `cekdata`: BOLEH LANJUT |
| M1 baru | 2020-01-02 09:05 → 2022-12-30 23:57, **1.062.423 bar**, sha256 `a5d935ee118f752645eaba647e347f98c6a5a9c0514e59d23b6b8548eee625a2` | Akuisisi K2 | 27.331–31.713 bar per bulan, 36/36 bulan terisi |
| M1 lewat API sebelum maxbars diubah | hanya mundur sampai ±2026-08-28 14:22 | Probe | Batas 100.000 bar |
| Riwayat M1 di cache terminal | `2016.hcc` (parsial, 8,35 MB) → `2026.hcc` | Nama/ukuran berkas cache | `2016–2019` di luar cakupan, tidak dibaca (insiden I2). Indikasi awal riwayat bar server ≈ 2016 |
| M5 | Tidak diukur | — | MT5 membangun M5 dari riwayat M1 yang sama |
| Raw tick bid/ask | Cache `202201` → `202612` (60 berkas `.tkc`, 1.337 MB) | Insiden I1 | Sinkronisasi berhenti sendiri di Jan 2022 walaupun yang diminta 2020 → **indikasi tick server baru mulai ±Jan 2022**. Belum terbukti; tick 2020–2021 tidak tersedia dari sumber ini |
| Target riset | Jan 2020 – Nov 2026 | — | **Bar: terpenuhi** (2020–2022 baru + 2023–2026 lama). **Tick: tidak terpenuhi** untuk 2020–2021 |

**Tick volume ≠ raw tick.** Pada bar M15 29 Jan 2026 17:15: `tick_volume` = 7.698 (jumlah perubahan harga yang dihitung server per
bar; `real_volume` = 0), sedangkan `copy_ticks_range` mengembalikan 7.712 rekaman tick bid/ask. Tick volume hanya proksi aktivitas
dan tidak bisa menggantikan spread atau urutan bid/ask.

**Batasan broker dan terminal yang terbukti malam ini:**
1. `Max bars in chart` membatasi data lewat API maupun export (default 100.000; kini 100.000.000).
2. Satu permintaan riwayat lama membuat terminal menyinkronkan **seluruh** rentang dari sekarang mundur sampai tanggal itu (bar: per
   tahun, tick: per bulan), dan **terminal melanjutkan sinkronisasi sesudah proses Python berhenti**.
3. Zscaler memutus koneksi terminal ke server.
4. Komisi, slippage, dan jenis akun tidak tersedia lewat API.

## 7. Candle anomali 29 Jan 2026 17:15 jam server (= 15:15 UTC = 22:15 WIB = 10:15 New York)

| Bar M15 (jam server) | O | H | L | C | Range | Tick vol | Spread (pt) |
|---|---|---|---|---|---|---|---|
| 16:45 | 5516,89 | 5522,33 | 5490,92 | 5496,68 | 31,41 | 8.153 | 30 |
| 17:00 | 5496,70 | 5496,70 | 5366,95 | 5384,12 | 129,75 | 8.663 | 30 |
| **17:15** | **5384,14** | **5386,58** | **5104,45** | **5188,32** | **282,13** | 7.698 | 30 |
| 17:30 | 5194,62 | 5257,22 | 5104,57 | 5125,46 | 152,65 | 7.562 | 30 |
| 17:45 | 5122,97 | 5211,06 | 5117,62 | 5182,39 | 93,44 | 8.180 | 30 |

- Angka bar 17:15 **identik** dengan CSV owner (range 282,13, ≈22× median).
- Tick 17:15–17:30: 7.712 rekaman. Bid tertinggi 5386,58 di 17:15:00,7; terendah 5104,45 di ±17:28:02. Penurunan bertahap lewat ribuan
  tick. Loncatan tick tunggal terbesar 30,75 (5144,72 → 5175,47), dan harga **tidak kembali** sesudahnya (5173,59). Bar berikutnya
  menguji ulang low (5104,57). Spread tick: min 0,30, median 0,65, maks 2,16.
- M1 Jan 2026 tidak bisa diambil saat itu karena batas maxbars (perbandingan M1 belum dilakukan).
- Sumber kedua (berita, bukan OHLC): emas jatuh lebih dari 4% dari rekor ±5.600 pada 29 Jan 2026 —
  [Trading Economics](https://tradingeconomics.com/commodity/gold/news/521265),
  [Business Today](https://www.businesstoday.in/personal-finance/investment/story/gold-slides-over-4-as-investors-booked-profits-after-record-high-silver-down-to-106-report-513580-2026-01-29),
  [Morningstar](https://global.morningstar.com/en-gb/markets/why-are-gold-silver-plunging).
- **Disposisi: kemungkinan besar volatilitas riil, bukan bad tick. Data tidak diubah dan tidak dihapus.** Ini dukungan, bukan
  pembuktian. Bar ini berada di periode holdout, jadi verifikasi ini hanya soal kualitas data. Screenshot chart masih tugas owner.
- Lonjakan lain di data 2020–2022 (belum dicocokkan dengan chart): 2021-08-09 01:45 range 73,12; 2020-02-24 01:00 28,17;
  2020-01-06 01:00 27,49; 2021-11-10 15:30 29,10.

## 8. Status Google Drive OAuth

| Langkah runbook | Status | Bukti |
|---|---|---|
| 1. Persiapan lokal | **DONE** | Worktree `1664e26a6a8b40747d0214605f83b1f878d7e668` di `%LOCALAPPDATA%\XAUUSD QuantLab\DriveOAuth-review`; venv Python 3.12.10 x64; `requirements-drive-oauth.txt` terpasang; `No broken requirements found` |
| Folder privat + ACL | **DONE** | `%LOCALAPPDATA%\XAUUSD QuantLab\DriveOAuth`, ACL hanya pengguna Windows owner (FullControl, inheritance diputus), NTFS, di luar folder sinkronisasi |
| Windows preflight | **`OFFLINE_PREFLIGHT_OK`** | Exit 0; C: ±147,8 GB bebas saat itu (cadangan 20 GB terpenuhi) |
| 2. Google Cloud (project, Drive API, Desktop client, scope `drive.file`) | NOT EXECUTED | Dijadwalkan besok |
| 3. `authorize` + `inspect` (PKCE, DPAPI) | NOT EXECUTED | Memerlukan langkah 2 |
| 4. `provision` + transfer sintetis + baca-ulang SHA-256 | NOT EXECUTED | Masing-masing butuh izin tertulis terpisah |
| Backup independen (B7) | **NOT ESTABLISHED** | Tidak berubah |
| Izin broker atas penyimpanan data | **NOT VERIFIED** | Tidak berubah |

Catatan: SHA `1664e26` dipilih owner (K3). Kode itu memuat perbaikan OA-IQA-02/03 yang belum diuji di Windows nyata, dan
mutation threshold belum diulang. Ini bukan penetapan peninjau.

## 9. Status native Windows dan MT5 (Phase 05C)

| Pemeriksaan | Hasil | Status |
|---|---|---|
| Koneksi Python ↔ MT5 | OK setelah Zscaler dimatikan; `initialize` 14 ms | PASS |
| Kesehatan terminal | build 6380, connected, algo trading nonaktif (`trade_allowed=False`) | PASS |
| Latensi | ping terminal ±196 ms (Access Server SG) | Tercatat |
| Sinkronisasi jam | `w32tm`: sumber **Local CMOS Clock**, sinkronisasi terakhir *unspecified*; offset vs `time.windows.com` **+0,93 s** (3 sampel) | **FAIL** |
| Penyimpanan | C: 475 GB, ±144 GB bebas; turun ±15 GB selama sesi, penyebab belum diketahui (folder tes ±0,2 GB, cache MT5 ±1,6 GB) | Perlu dicek |
| Memori | RAM bebas 0,7–1,1 GB dari 8 GB; pagefile 8,9 GB (terpakai 1,7 GB) | Risiko |
| Kesiapan collector (tes realtime Windows) | `tests/realtime`: 244 passed, **33 failed**, 6 errors | **FAIL** |
| Timeout dan recovery | Tidak diuji langsung; IPC timeout terkonfirmasi saat terminal tidak terhubung | Tidak diuji |
| Pilot 2 jam | Tidak dijalankan (tidak ada izin tertulis) | NOT EXECUTED |

Penyebab utama kegagalan tes realtime di Windows:
- **13 kegagalan:** `xauusd/realtime/market_data/tick_journal.py:842-843` memanggil `os.fsync()` pada handle yang dibuka read-only
  (`"rb"`), yang di Windows menghasilkan `OSError: [Errno 9] Bad file descriptor`. Jalur replay/publikasi jurnal tick gagal di Windows.
- `signal.SIGKILL` tidak ada di Windows (1); pola pesan error berbeda di Windows (3); `SDK_INTERRUPTED_IPC` (1).
- Berkas kegagalan: `test_phase_05c_r2_delta_iqa` (6), `r2_integrity` (7), `r3_iqa_delta` (7), `r3_reliability` (2), `r4_hardening` (1),
  `r5_2_integration` (1), `r5_2_storage` (4), `r5_isolation` (2), `r_independent_qa` (2), `r_tick_capture` (1).
- Engineering yang memperbaiki; sesi ini tidak mengubah kode realtime.

## 10. Insiden gate (dilaporkan apa adanya)

**I1 — Unduhan tick tidak disengaja (±1.337 MB).** Probe cakupan Tugas 4 meminta 1 menit tick per tahun 2020–2026. Permintaan tahun
2020 membuat terminal menyinkronkan seluruh tick GOLD mundur bulan demi bulan dari Des 2026, dan sinkronisasi **berlanjut sesudah
proses Python dihentikan**. Berhenti sendiri di `202201` (22:18:15). Hasil: 60 berkas `.tkc`, ±1.337 MB, di cache MT5 lokal saja.
Keputusan owner K1: dibiarkan, tidak dipakai.

**I2 — Bar di luar cakupan (±69 MB).** Akuisisi K2 (bar 2020–2022) memicu sinkronisasi M1 mundur. Penjaga skrip berhenti saat
`2019.hcc` muncul (0,66 MB), tetapi terminal melanjutkan sendiri: `2019` penuh, `2018`, `2017`, `2016` (23:03:39–23:04:10). Owner
memutuskan lanjut (K2b) berdasarkan angka 0,66 MB. Skala sebenarnya baru diketahui sesudahnya. Penjaga run kedua tidak menandainya
karena baseline-nya sudah memuat berkas tersebut. Berkas 2016–2019 tidak dibaca dan tidak diekspor. Tidak ada tick yang berubah.

**Pelajaran untuk prosedur:** setiap permintaan riwayat ke MT5 dapat memicu sinkronisasi penuh dari sekarang sampai tanggal yang
diminta, dan sinkronisasi itu tidak berhenti saat klien berhenti. Pemeriksaan cakupan "terbatas" harus membaca cache yang sudah ada,
tidak meminta tanggal lama ke server. Penjaga harus membandingkan dengan potret sebelum permintaan pertama, bukan potret per run.

## 11. Keputusan tertulis owner sesi ini

| Kode | Keputusan |
|---|---|
| K1 | Cache tick I1 dibiarkan, dicatat sebagai insiden, tidak dipakai sampai ada persetujuan akuisisi |
| K2 | Akuisisi historis terbatas: GOLD saja, bar M1/M15 2020–2022, tanpa tick, pantau penyimpanan, berhenti bila di luar cakupan, simpan lokal, periksa kualitas. **Bukan** izin backtest atau Phase 04 |
| K2b | Lanjut export sesudah penjaga berhenti di `2019.hcc` (diputuskan dengan informasi 0,66 MB; lihat I2) |
| K3 | Kode OAuth memakai `1664e26` (main terbaru) |
| K4 | Buka demo Ultra Low Micro tanpa deposit; ekspor dan bandingkan; tanpa unduhan historis, tanpa order; bila tidak tersedia → BLOCKED, jangan akun real |
| K5 | Micro tidak tersedia di portal owner → Tugas 6 PARTIAL; jangan buat akun demo Standard tambahan; pakai spec Standard terverifikasi; Micro tetap skenario riset belum qualified |

## 12. Blocker tersisa

1. **PR #52** belum di-merge (menunggu CI `uji` dan review). Sampai itu terjadi, `main` masih memakai heuristik "Asia paling sepi".
2. **Otorisasi backtest diagnostik** 2020–2022 (L5) belum diberikan.
3. **D-TZ** belum diputuskan.
4. **Tick 2020–2021** tampaknya tidak tersedia dari XM (H1/B2 tetap BLOCKED).
5. **Komisi, slippage, dan jenis akun** tidak terbaca lewat API (H4/H9); spec tetap `qualified: false`.
6. **Micro** tidak tersedia (amandemen 01 jalur cent/micro tanpa bukti).
7. **Google OAuth** langkah 2–4 belum dijalankan; B4 belum selesai; B7 NOT ESTABLISHED.
8. **Jam Windows tidak tersinkron** (+0,93 s).
9. **Collector realtime gagal di Windows** (`os.fsync` read-only dan lainnya).
10. Kalender berita historis (B3) belum qualified; blackout §7 tidak diterapkan di backtest diagnostik.

## 13. Keputusan yang membutuhkan owner

1. **D-TZ:** bukti malam ini — data 2020–2022: `Europe/Athens` 1 minggu meleset, `NY+7` 11; data 2023–2026 (cekdata sebelum `NY+7`
   ada): `Europe/Athens` 0. Server XM tampaknya mengikuti DST Eropa.
2. **Otorisasi tertulis backtest diagnostik L5** (`xauusd.diagnostik`, development window saja, sesudah PR #52 dan D-TZ).
3. **Izin terpisah** untuk OAuth `provision --approve CREATE_PRIVATE_ROOT` dan `upload --approve WRITE_SYNTHETIC`, setelah langkah 3 berhasil.
4. **Disposisi cache** di luar cakupan (I1 tick 2022–2026, I2 bar 2016–2019): tetap disimpan atau dihapus.
5. Apakah memakai akun hedging ini sebagai akun acuan, mengingat simbolnya `GOLD`, bukan `GOLD.i#`.

## 14. Rekomendasi pekerjaan berikutnya

- **Owner (besok):** lihat §16.
- **Engineering:** perbaiki `os.fsync` pada handle read-only di `tick_journal.py` (buka dengan mode tulis atau lewati fsync berkas di
  Windows), `signal.SIGKILL` di tes, dan pola pesan error Windows; lalu ulangi `tests/realtime` di runner Windows. Tambahkan catatan
  "MT5 menyinkronkan riwayat penuh dan berlanjut sesudah klien berhenti" di runbook probe MT5.
- **Peninjau:** review PR #52 (dua commit: versi owner dan merge v1.26).
- **Log master / progres / tugas:** catat status §3, insiden I1/I2, dan keputusan K1–K5.

## 15. Checklist tugas owner

- [x] Sinkronisasi repo tanpa kehilangan perubahan lokal
- [x] Revisi cekdata dipublikasikan (PR #52 dibuat)
- [x] Koneksi Python ↔ MT5 dipulihkan (Zscaler dimatikan)
- [x] Spesifikasi Standard diekspor dan dibandingkan
- [x] Candle 29 Jan 2026 diverifikasi lewat bar dan tick (tanpa mengubah data)
- [x] Pendaftaran Micro diperiksa (tidak tersedia)
- [x] `Max bars in chart` dinaikkan; bar M1/M15 2020–2022 diakuisisi dan dicek kualitasnya
- [x] OAuth langkah 1 + preflight
- [ ] Screenshot chart 29 Jan 2026 17:15 (dan 2021-08-09 01:45)
- [ ] Merge PR #52 sesudah CI dan review
- [ ] OAuth langkah 2–4
- [ ] Sinkronisasi jam Windows
- [ ] Keputusan D-TZ dan otorisasi L5

## 16. Tugas owner besok (10 Desember 2026)

1. **PR #52:** cek check `uji`. Kalau hijau dan sudah ditinjau, merge lewat GitHub (jangan melewati branch protection). Kalau merah,
   kirim log-nya.
2. **Jam Windows:** Settings → Time & language → Date & time → nyalakan *Set time automatically* → **Sync now**. Kemudian cek dengan
   `w32tm /stripchart /computer:time.windows.com /samples:3 /dataonly` (target offset di bawah ±0,1 s). Kalau Zscaler aktif, cek ulang
   dengan Zscaler menyala dan mati.
3. **Google OAuth langkah 2** (browser, ±15 menit): project baru tanpa Billing → enable Google Drive API → Audience: Personal mode, atau
   External/Testing dengan hanya akun owner sebagai test user → Data Access: hanya `.../auth/drive.file` → Client: Desktop app →
   unduh JSON langsung ke `%LOCALAPPDATA%\XAUUSD QuantLab\DriveOAuth\client.oauth.json`. Jangan dibuka atau dikirim ke siapa pun.
4. **Google OAuth langkah 3** (PowerShell sendiri):
   ```powershell
   Set-Location "$env:LOCALAPPDATA\XAUUSD QuantLab\DriveOAuth-review"
   $python = ".\.venv\Scripts\python.exe"
   & $python -m scripts.low_storage.drive_diagnostic authorize
   & $python -m scripts.low_storage.drive_diagnostic inspect
   ```
   Kirim hanya baris status (`AUTHORIZATION_BOUND`, `READ_ONLY_OK free_bytes=… folder=pending`). Sesudah itu putuskan izin `provision`
   dan `upload` (masing-masing tertulis).
5. **Screenshot** chart GOLD M15 di sekitar 29 Jan 2026 17:15 dan 9 Agu 2021 01:45 (jangan mengubah data).
6. **Keputusan tertulis:** D-TZ, otorisasi L5, dan disposisi cache I1/I2.
7. **Pilot 2 jam:** tetap jangan dijalankan. Selain belum ada izin, collector gagal di Windows dan jam belum tersinkron.

Lokasi bukti lokal (tidak di-commit): `%USERPROFILE%\xauusd_evidence\` (spec JSON, probe, laporan akuisisi, keputusan owner),
`data\cek_data_2020_2022.txt`, `data\XAUUSD_M15_2020_2022.csv`, `data\XAUUSD_M1_2020_2022.csv`.
