# Lembar keputusan owner — satu balasan untuk semua

**Tanggal:** 9 Desember 2026. **Basis:** `main` `d439f64`.
**Sumber:** [remediasi v1.25 bagian J](XAUUSD_CONSOLIDATED_REMEDIATION_V125.md),
[checklist konsolidasi bagian D](XAUUSD_OWNER_CHECKLIST_CONSOLIDATED.md),
[matriks kesiapan historis](XAUUSD_HISTORICAL_VALIDATION_READINESS.md), [review B1](XAUUSD_B1_REVIEW.md).

Lembar ini tidak memutuskan apa pun. Lembar ini hanya mengumpulkan semua keputusan yang masih terbuka di satu
tempat. Setiap butir memuat apa yang diputuskan, opsi yang ada, rekomendasinya, dan apa yang terbuka sesudahnya.
Balas dengan blok template di bagian akhir. Butir yang tidak dijawab tetap terbuka, dan semua gerbang fail-closed
tetap berlaku.

Yang **tidak** bisa diubah oleh keputusan apa pun di sini: urutan TRADING_PLAN §8 (backtest → demo → live 0,25%
→ risiko penuh), kriteria lolos §8, blackout §7, dan lot minimum §3.2.

## Sudah diputuskan, tidak ditanyakan lagi

| Butir | Keputusan | Sumber |
|---|---|---|
| F1/F2 (B1) | Diterima sebagai keterbatasan tercatat; semantik DATA_GAP tidak diubah | Adendum 9 Des di [review B1](XAUUSD_B1_REVIEW.md) |
| Support XM (C1–C3) | Tidak menghubungi support XM saat ini; verifikasi teknis sendiri lewat MT5 | Log v1.25, PR #43 |
| RQ-01 varian utama | Akun cent/micro dulu, tangga modal sebagai cadangan | [Amandemen 01](XAUUSD_SMALL_CAPITAL_PREREG_AMENDMENT_01.md) (ambangnya masih D6) |

---

## Kelompok 1 — Jalur menuju tahap 10–11 (paling menentukan kecepatan)

### D-SCOPE — Pangkas cakupan tahap 8–9? (baru)

**Apa yang diputuskan.** Peta progres sekarang mensyaratkan pilot realtime 2 jam (tahap 8) dan akuisisi tick
bid/ask berkualifikasi Jan 2020 – Nov 2026 (tahap 9) sebelum Phase 04 (tahap 10). Hampir semuanya terblokir di
luar kendali engineering: provider belum ada yang lolos, XM dan Dukascopy menolak akses dari cloud, hak data
belum jelas, dan backup independen belum ada.

Fakta yang relevan: TRADING_PLAN §8 langkah 1 hanya mewajibkan **backtest tiap strategi dengan
`python -m xauusd.run`, minimal 200 trade atau 12 bulan data M15**, dengan kriteria PF ≥ 1,3, max DD ≤ 15%, dan
expectancy > 0,15R. Data tick dan pilot realtime adalah standar riset yang ditambahkan proyek ini, bukan syarat
rulebook. Eksekusi tetap manual di MT5, jadi sistem realtime (05A–05C) tidak dibutuhkan untuk trading.

**Opsi.**

| Opsi | Isi | Untung | Rugi |
|---|---|---|---|
| **A. Tetap penuh** | Tahap 7 → 8 → 9 → 10 → 11 seperti sekarang | Bukti paling kuat: spread dan slippage dari tick asli | Waktunya tidak bisa diperkirakan. Tahap 9 BLOCKED tanpa provider yang lolos |
| **B. Jalur ramping** | Tahap 8 dipindah ke **sesudah** tahap 11 (opsional, hanya kalau kelak butuh sinyal otomatis). Tahap 9 diganti **kualifikasi export M15 MT5 milikmu** (cekdata, verifikasi candle anomali, SHA-256, kedalaman histori) ditambah kalender berita (D3). Tahap 10 = Phase 04 memakai data M15 itu, dengan keterbatasan tertulis | Tahap 10 bisa dimulai begitu datamu lolos cek dan izin diberikan. Tidak menunggu provider | Spread dan biaya memakai asumsi konservatif, bukan tick asli. Bid-only. Hasil diberi label **"M15-qualified, bukan tick-qualified"** |
| **C. Hibrida** | Jalankan B sekarang. A tetap berjalan pelan di belakang sebagai konfirmasi kemudian, kalau provider tersedia | Cepat dan tetap ada jalan ke bukti kuat | Ada dua jalur yang perlu dijaga |

**Rekomendasi: C.** Alasannya, forward test demo di §8 langkah 2 (1 bulan / 30 trade, menyimpang ≤ 30% dari
backtest) adalah pemeriksaan sungguhan terhadap realita biaya broker. Jalur ramping tidak melompati gerbang itu.

**Syarat kalau memilih B atau C. Semua dikerjakan sebelum melihat hasil apa pun:**
1. **Kedalaman export.** Kamu cek bar pertama di export M15 (`cekdata` menampilkannya). Protokol v2 memakai fold
   mulai 2020 dengan 12 bulan training. Kalau export baru dimulai, misalnya, 2022, jendela fold harus diamandemen
   **sebelum** data dilihat.
2. **Holdout tetap terkunci** (2025-01-01 – 2026-12-01). Dibuka sekali saja di akhir, untuk konfirmasi.
3. **Amandemen protokol bertanggal** yang mencatat: sumber data M15 MT5, asumsi biaya, label keterbatasan, dan
   bahwa tahap 8 ditunda. Amandemen ini ditulis engineering dan disetujui kamu sebelum Phase 04 dijalankan.
4. **Izin tertulis B5** tetap wajib. Bedanya, cakupannya cukup "Phase 04 atas export M15 MT5 milik owner".

**Yang terbuka sesudahnya.** Dengan B atau C, jalur kritis menjadi: push revisi `cekdata` → cek kedalaman dan
candle 29 Jan → D3 kalender → amandemen protokol → B5 → Phase 04 → demo §8. OAuth Google, backup S3, dan pilot
realtime keluar dari jalur kritis.

### D-H1 — Cakupan backtest diagnostik

**Apa.** Rentang data yang boleh dipakai backtest diagnostik CLI v1 sebelum Phase 04.
**Opsi.** (A) hanya < 2023-01-01; (B) izinkan 2023–2025 dan catat kontaminasi fold validasi; (C) seluruh data,
sehingga holdout harus dideklarasikan ulang. Tambahan: `--until` dibuat wajib (fail-closed) untuk data nyata.
**Rekomendasi: A + fail-closed.**
**Catatan.** Kalau exportmu tidak punya bar sebelum 2023, opsi A berarti tidak ada backtest diagnostik. Dengan
D-SCOPE B/C itu tidak masalah: lewati diagnostik dan langsung ke Phase 04 yang terprotokol.
**Sesudahnya.** Engineering menerapkan penegakan `--until`.

### B5 — Izin tertulis eksekusi historis

**Apa.** Izin untuk menjalankan Phase 04, plus pilot akuisisi kalau memilih A.
**Opsi.** Belum sekarang; atau beri izin dengan cakupan tertentu.
**Rekomendasi:** beri izin **bersyarat**, berlaku setelah syarat D-SCOPE 1–3 terpenuhi dan B1 ditutup. Dengan
begitu tidak perlu satu putaran tanya-jawab lagi.
**Sesudahnya.** Phase 04 bisa langsung dijalankan begitu syaratnya hijau.

---

## Kelompok 2 — Menutup blocker kode

### D1 — Terima verifikasi lintas-agen sebagai penutupan CR-IQA-01

**Apa.** CR-IQA-01 (stop di bar kedua terlewat, backtest terlalu optimis) sudah diperbaiki dan diverifikasi
lintas-agen, tetapi belum QA independen.
**Opsi.** (a) Terima verifikasi lintas-agen; (b) minta peninjau independen terpisah.
**Rekomendasi: (b) untuk F0, (a) untuk sisanya.** Peninjau independen untuk F0 cukup satu sesi Claude yang bukan
penulisnya, jadi biayanya murah. Bug yang membuat backtest terlalu optimis adalah jenis bug yang paling mahal
kalau lolos.
**Sesudahnya.** B1 → CLOSED WITH LIMITATIONS, dan blocker CR-IQA-01 untuk Phase 04 terangkat.

### D-F0 — Perbaikan F0 (B1)

**Apa.** Perbaikan F0 dari PR #41 sudah ada di `main` sejak `ff38fa3`, tetapi belum ditinjau.
**Opsi.** (a) Pertahankan, setelah ditinjau sesi lain, dan catat delta re-freeze; (b) nyatakan keluaran 03B
`legacy` tidak dipakai untuk keputusan apa pun.
**Rekomendasi: (a).**
**Sesudahnya.** Satu sesi peninjau menulis review; engineering mencatat delta re-freeze.

### D5 — Konfirmasi merge kode riset 03B/03C ke `main`

**Apa.** PR #31 sudah membawa kode riset ke `main`. Cabangnya disiapkan dengan catatan "menunggu D5".
**Opsi.** "D5 ya" (sah); "D5 tidak, kembalikan".
**Rekomendasi: ya.** Phase 04 membutuhkan kode ini.
**Sesudahnya.** B15 tertutup.

### D-B16-1 — Agregasi probabilitas RQ-01 lintas fold

**Opsi.** (a) per fold saja; (b) gabung semua fold dengan bobot sama; (c) fold terburuk sebagai ringkasan,
ditambah (a).
**Rekomendasi: (c),** dicatat sebagai amandemen bertanggal sebelum ada data.

### D-B16-2 — Pemetaan alasan penolakan 03C

**Usulan pemetaan:** `NEWS_BLACKOUT` → BLACKOUT; `POSITION_*` → EXPOSURE_CAP; `ENTRY_QUOTE_MISSING`,
`INVALID_QUOTE`, `ATR_UNAVAILABLE`, `NEWS_UNAVAILABLE` → MISSING_EVIDENCE.
Untuk `SPREAD_ATR_LIMIT`, `MARKET_CLOSED_ENTRY`, `SESSION_EXPIRED`, `SUPERSEDED`, `INVALID_BRACKET`, opsinya:
(a) dikeluarkan dari penyebut; (b) masuk MISSING_EVIDENCE; (c) kategori baru lewat amandemen.
**Rekomendasi:** usulan pemetaan + **(c),** supaya tidak ada yang hilang diam-diam dari penyebut.

### D-B16-3 — Urutan skip di akun

**Apa.** Urutan skip hulu → `RUINED` → `MIN_LOT` → `MARGIN`, dan trade `censored` tetap dieksekusi.
**Rekomendasi: konfirmasi.**
**Sesudahnya (D-B16-1..3).** Simulator siap dipakai untuk keluaran Phase 04, setelah review ulang B16.

### LOW-3 — Swap di risiko rencana

**Opsi.** (a) tetap di luar; (b) masukkan perkiraan swap.
**Rekomendasi: (b)** setelah spec swap qualified (B17). Sampai itu terjadi, (a).

### D-CI — Review independen di ruleset GitHub

**Opsi.** (1) wajib 1 approval, butuh akun GitHub kedua; (2) check wajib "ada catatan review untuk SHA kepala"
di `xauusd/research/**` dan `xauusd/smallcap/**`; (3) tetap 0 approval dengan disiplin proses.
**Rekomendasi: (2) + (3).** Ruleset tidak diubah tanpa jawabanmu.

---

## Kelompok 3 — Data, broker, penyimpanan

### D3 — Sumber kalender berita historis

**Apa.** Kalender point-in-time dibutuhkan agar blackout §7 bisa diterapkan di Phase 04.
**Opsi.** (a) penawaran tertulis Trading Economics dengan manifest cakupan 2020–2026 (berbayar); (b) kalender
resmi AS yang dirakit dari rilis Fed, BLS, BEA, dan Census, dengan provenance per baris (gratis, lebih banyak
kerja engineering); (c) evaluasi ulang.
**Rekomendasi: (b)** untuk jalur ramping. Engineering bisa mengerjakannya dari cloud tanpa akun. Kalender itu
tetap harus lolos uji kelengkapan dan timestamp yang sama.
**Sesudahnya.** Engineering mulai merakit dan mengkualifikasi kalender.

### D6 — Ambang amandemen 01 RQ-01

**Apa.** Varian cent dinyatakan gugur kalau > 20% peluang development ter-skip karena lot minimum di arm 1%.
Tangga modal cadangan USD 100 → 250 → 500 → 1.000 → 2.000.
**Rekomendasi:** konfirmasi apa adanya. Ambang ini harus dibekukan sebelum ada data.

### D2 — Tunda AWS S3

**Apa.** Backup independen (S3) belum ada. Gerbang N6 menahan pilot historis.
**Opsi.** (a) tunda S3 dan pertahankan N6; (b) tunda S3 dan ubah N6.
**Rekomendasi:** dengan D-SCOPE B/C, **tunda S3 dan pertahankan N6.** Akuisisi tick tidak ada di jalur kritis,
jadi N6 tidak menghalangi apa pun. Data sumber tetap tidak dihapus.

### O-H2 — Pilot akuisisi historis

**Apa.** Hanya relevan kalau memilih D-SCOPE A atau C, dan hanya kalau C3 (izin broker) = boleh.
**Rekomendasi:** belum sekarang. Jawab "nanti".

---

## Template balasan

Salin, ubah yang perlu, kirim:

```
D-SCOPE: C
D-H1: A + fail-closed
B5: izin bersyarat (setelah syarat D-SCOPE 1–3 dan B1 tutup)
D1: (b) untuk F0, (a) sisanya
D-F0: a
D5: ya
D-B16-1: c
D-B16-2: usulan + c
D-B16-3: konfirmasi
LOW-3: a sekarang, b setelah B17
D-CI: 2 + 3
D3: b
D6: konfirmasi
D2: tunda S3, N6 tetap
O-H2: nanti
Bar pertama export M15-ku: ____ (isi setelah cekdata)
```
