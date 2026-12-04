# Phase 02B · Reproduksibilitas

Pipeline memverifikasi checksum fisik raw dan Parquet dan menghitung ulang
logical-content hash berurutan untuk normalized, validated dan processed.
Perbandingan independen memakai dua data root dengan input dan konfigurasi
yang sama. Rilis mencakup raw inventory hash, schema, calendar dan pipeline
version serta processing config hash.

| Sampel HistData | Logical SHA-256 processed | Bukti |
|---|---|---|
| 2020-volatility | `02626cd3326103bbb2794b388f304588bfae3ae1dc116b6429475d34a7104f39` | Verify ulang semua layer |
| 2022-holiday | `f4c62eac8229582a0069336c71537f0397f6574a8bccba84ca3e8e39008217e5` | Verify ulang semua layer |
| 2024-dst | `1757155e6ba19377f93a62790bc80967a4c2b12cbc3c75cca3dd6750240958fd` | Verify ulang semua layer |
| 2026-dst-m1 | `1be00199def0241c2a4cf62074f8244d62a6e0e2461053cfe49d379b4e669dd4` | Replay independen identik |
| 2026-dst-tick | `493770c04628dd2013efecc78cf7ef3d2cfd1f7f842a7bf3ba805f2c4c8c9305` | Verify ulang semua layer |

Kedua replay offline fixture Dukascopy dengan sumber sintetis menghasilkan
hash yang identik di semua layer dan urutan candle yang sama. Prefix
invariance diuji pada M5, M15, H1 dan H4. Field observasi dan availability
harus identik, sementara dataset_version berubah mengikuti cakupan rilis.
Tes publication latency mengunci as-of lookup dan cutoff ekspor.

Checksum file dicatat untuk mendeteksi modifikasi dan byte-level integrity.
Kesetaraan logical hash tidak menetapkan file Parquet byte-identical antar
versi writer. Dukascopy nyata belum menghasilkan dataset untuk replay.

Periksa [dataset manifests](PHASE_02B_PILOT_DATASET_MANIFESTS.json),
[raw manifests](PHASE_02B_PILOT_MANIFEST.json) dan
[instruksi reproduksi](PHASE_02B_SOURCE_QUALIFICATION_REPORT.md).
