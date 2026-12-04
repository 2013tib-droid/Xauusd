# Phase 02B-SQ · HistData sebagai kandidat primary historical research feed

**Keputusan · HOLD.** HistData belum layak dipromosikan sebagai sumber primer untuk target XAUUSD UTC 2020-01-01 sampai 2026-12-01 (eksklusif). Arsip terbaru yang diperoleh untuk M1 dan tick berhenti pada 13 November 2026. Pada M1 November ditemukan 749 timestamp dengan harga OHLC yang berbeda untuk menit yang sama. Kalender feed dan hak penggunaan masih terbuka. [Coverage](PHASE_02B_HISTDATA_COVERAGE_REPORT.md) · [Kalender](PHASE_02B_HISTDATA_CALENDAR_REPORT.md) · [Provenance dan hak penggunaan](PHASE_02B_HISTDATA_LICENSE_REPORT.md)

| Dimensi | Verdict | Dasar |
|---|---|---|
| 1. HistData technical suitability | **NOT QUALIFIED** | Format dapat diproses. Sampel target terbaru memperlihatkan konflik OHLC dan ketertinggalan observasi, dan metodologi feed belum diketahui. |
| 2. HistData usage rights | **UNRESOLVED** | Publikasi bebas biaya dan tujuan backtesting didokumentasikan. Grant yang eksplisit untuk pipeline, signal dan retensi masih perlu konfirmasi. |
| 3. Historical calendar | **NOT VERIFIED** | Fixed UTC−05:00 terverifikasi untuk serialisasi berkas. Jam sesi, pengecualian dan insiden feed historis belum dapat diatribusikan. |
| 4. Historical coverage | **NOT VERIFIED** | Katalog mencantumkan 83 bulan. Arsip terbaru parsial dan expected active minutes belum diketahui. |
| 5. Cross-provider validation | **NOT VERIFIED** | Tidak ada sampel harga independen yang diperoleh melalui kanal resmi yang diuji. |
| 6. Pipeline implementation | **REVISION REQUIRED** | Regresi dan export gate lulus. Klasifikasi konflik perlu membedakan harga dari flag urutan dan membawa konflik lintas tahap. Kualifikasi feed dan kalender masih terbuka. |
| 7. Historical dataset acceptance | **NOT VERIFIED** | Tidak ada denominator verifikasi coverage atau bukti penerimaan seluruh jendela. Konflik dan freshness menghalangi promosi. |
| 8. Full backfill recommendation | **HOLD** | Diperlukan bukti hak dan jadwal historis, resolusi konflik, kelengkapan publikasi, pembanding independen dan review GPT. |

## Ruang lingkup data dan peran provider

HistData tetap kandidat sumber riset dengan data tick dan M1 sebagai input terpisah. Versi processed membentuk M5, M15, H1 dan H4 pada batas UTC dan mempertahankan identitas source, kind, raw hash, config dan calendar version. Dukascopy dievaluasi sebagai referensi pasar independen, XM/MT5 sebagai referensi eksekusi broker, dan OANDA sebagai pembanding candle opsional. Perbandingan tidak memasukkan harga provider lain ke seri HistData. [Konsistensi](PHASE_02B_HISTDATA_CONSISTENCY_REPORT.md) · [Pipeline](../docs/DATA_PIPELINE_RUNBOOK.md)

## Hasil quality gates

| Gate | Hasil |
|---|---|
| Critical structural errors dan konflik OHLC | Konflik raw terbaru belum terselesaikan. Karantina memblokir ekspor. Satu grup konflik lintas hari masih menyisakan satu bar pada layer validated. |
| Invalid accepted OHLC, negative accepted spread, konflik accepted dan timestamp ambiguity | Tidak ada ekspor accepted dari pilot. Validasi negatif dan konversi UTC diuji dengan fixture. Nilai struktural aktual dilaporkan per bulan. |
| Lookahead, provider substitution, dan dataset identity | Prefix invariance, batas publikasi timeframe, scope kalender dan pemeriksaan sidecar lulus pada kandidat. Pilot memakai satu provider per dataset. |
| Missing ratio bulanan dan overall ≤0,5% | NOT VERIFIED. Expected active minutes belum diketahui dan rasio tetap `null`. Gap observasi dari lima menit ditandai untuk investigasi. |
| Reproducibility | SHA-256 raw, identitas logis dan checksum fisik dicatat. Rincian rebuild kandidat dan pemeriksaan parity tersedia pada laporan tes. |

## Gate dan disposition QA

- **QA-02B-01 OPEN**. Katalog dan sampel aktual membuktikan akses dan parsing. Konflik November dan provenance/rights masih terbuka.
- **QA-02B-02 OPEN**. Kalender historis tertanggal yang cocok dengan feed belum tersedia. Monthly dan overall missing ratio bernilai `null`. Batas 0,5% dan investigasi minimum lima menit tetap berlaku.
- **QA-02B-03 RUNTIME PASS**. Ekspor accepted membutuhkan dataset `ACCEPTED`, identitas yang cocok, resolusi karantina dan preflight. Sampel `NOT VERIFIED` tetap tertahan.
- **QA-02B-04 RUNTIME PASS pada fixture**. Gap aktif memblokir accepted export, termasuk pada rasio M1 di bawah toleransi. Penerapan preflight di launcher backtest riil masih perlu diselesaikan.
- **QA-02B-05 RUNTIME VERIFIED untuk lima pilot lama**. Dua clean rebuild dari data root terpisah masing-masing memverifikasi 203 Parquet. Lihat perbandingan per layer pada [laporan tes](PHASE_02B_SQ_TEST_REPORT.md).
- **QA-02B-06 RUNTIME PASS pada fixture**. Kalender provider/instrumen atau broker/server yang tidak cocok tidak dapat diwariskan.

Tidak ada accepted dataset yang diperkenalkan. Bukti sintetik mencakup bid spread, invalid OHLC, duplikat, timestamp ambigu, identitas, lookahead, dan isolation antarsumber. Bukti real-data mencakup quality flag, blocked accepted export, alignment, file checksum dan coverage yang belum terverifikasi. [Laporan tes](PHASE_02B_SQ_TEST_REPORT.md) · [QA handoff](PHASE_02B_SQ_QA_HANDOFF.md)

HistData Support dapat menutup tiga ketidakpastian awal melalui konfirmasi hak, pemetaan feed ke kalender historis, dan penelusuran ZIP November dengan checksum. Bila bukti kalender atau lisensi tetap tidak tersedia, jalankan kualifikasi independen terhadap satu sumber alternatif dengan akses dan hak yang dapat diverifikasi, misalnya kanal Dukascopy dengan perjanjian penggunaan yang sesuai dan dokumentasi historis yang tertaut ke feed. Keputusan pergantian provider memerlukan persetujuan tersendiri. [HistData Support](https://www.histdata.com/support/) · [Dukascopy export](https://www.dukascopy.com/api/data/get/historical-data-export) · [Dukascopy website terms](https://www.dukascopy.com/swiss/english/legal-pages/terms-of-use/)
