# Phase 02B-SQ · Storage dan performa HistData XAUUSD

Ukuran memakai MB desimal, memori peak RSS memakai MiB. Waktu unduh mencakup form, jeda akses, transfer, dan pemeriksaan awal ZIP. Waktu transformasi mengukur normalize, validate dan aggregate untuk M1. Tick bulanan diukur dengan scan kolumnar, termasuk ekstraksi CSV, parsing, validasi dan Parquet M1/M5/M15/H1/H4. Runtime lokal memakai dua vCPU dan pekerjaan pengujian lain berbagi CPU. Arsip dan Parquet disimpan pada direktori privat di luar repository.

| Bulan UTC | Sumber | ZIP utama MB | Unduh s | Normalized MB | Validated MB | Processed MB | Proses s | Peak MiB |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2020-03 | m1 | 4.32 (tahun) | 3.29 | 0.86 | 0.86 | 2.38 | 13.77 | 188.1 |
| 2021-11 | m1 | 4.25 (tahun) | 3.99 | 0.80 | 0.80 | 2.26 | 21.33 | 188.5 |
| 2022-12 | m1 | 4.36 (tahun) | 4.00 | 0.74 | 0.74 | 2.15 | 21.23 | 187.1 |
| 2023-03 | m1 | 3.63 (tahun) | 3.93 | 0.64 | 0.64 | 2.00 | 15.85 | 181.3 |
| 2024-11 | m1 | 4.36 (tahun) | 4.10 | 0.79 | 0.79 | 2.20 | 19.15 | 189.9 |
| 2025-03 | m1 | 4.56 (tahun) | 3.99 | 0.81 | 0.81 | 2.26 | 18.85 | 188.9 |
| 2026-03 | m1 | 0.44 | 4.11 | 0.93 | 0.93 | 2.45 | 19.29 | 192.8 |
| 2026-11 | m1 | 0.21 | 4.00 | 0.44 | 0.40 | 1.08 | 14.88 | 190.7 |
| 2020-03 | tick | 45.78 | 5.16 | 58.91 | 58.91 | 2.22 | 333.92 | 1395.8 |
| 2022-12 | tick | 22.95 | 3.86 | 28.71 | 28.71 | 1.84 | 184.39 | 937.7 |
| 2026-03 | tick | 75.22 | 6.58 | 91.79 | 91.79 | 2.29 | 367.81 | 1527.0 |
| 2026-11 | tick | 23.25 | 4.07 | 42.86 | 42.86 | 1.11 | 191.06 | 1340.9 |

ZIP M1 tahunan tidak menyediakan ukuran kompresi per bulan. Pembagian ukuran ZIP tahunan dengan 12 hanya memberi rata-rata arsip bulanan. Partisi pendamping tetap diperhitungkan dalam waktu proses dan direferensikan pada inventory. November 2026 parsial dan dipisahkan dari extrapolasi. [Inventory](PHASE_02B_HISTDATA_INVENTORY.json) · [Metrik pilot](PHASE_02B_HISTDATA_MONTHLY_COVERAGE.json)

## Estimasi 83 bulan · low, base, high

Min, median dan maksimum diambil dari pilot non-freshness per sumber. Untuk ZIP M1, enam total tahunan dihitung dari ukuran aktual, lalu ditambah 11 bulan memakai min/median/maks dari ZIP bulanan 2026 non-freshness yang diperoleh. Estimasi ZIP tick memakai tiga partisi pilot utama. Estimasi layer Parquet mengalikan metrik per bulan dengan 83 per format. Biaya tambahan akibat partisi ujung 2019, alat build, indeks, quarantine, versi arsip, backup dan staging belum tercakup.

| Komponen | Low | Base | High |
|---|---:|---:|---:|
| Raw M1 | 0.03 GB | 0.03 GB | 0.03 GB |
| Raw tick | 1.91 GB | 3.80 GB | 6.24 GB |
| Parquet normalized | 2.44 GB | 4.96 GB | 7.70 GB |
| Parquet validated | 2.44 GB | 4.96 GB | 7.70 GB |
| Parquet processed | 0.32 GB | 0.37 GB | 0.39 GB |
| Raw + tiga layer terukur | 7.13 GB | 14.11 GB | 22.06 GB |
| Unduh berurutan | 6.27 menit | 8.26 menit | 10.27 menit |
| Unduh + transformasi diagnostik | 4.67 jam | 8.28 jam | 9.14 jam |
| Unduh + pipeline kandidat + verifikasi | 31.15 jam | 60.50 jam | 85.80 jam |
| Raw + tiga layer pipeline kandidat (perkiraan) | 9.42 GB | 18.71 GB | 29.14 GB |

Referensi kanonik tick bulanan 2022-12 memproses 3,391,139 quote dalam 926.9 s dan memverifikasi layer dalam 397.9 s. Peak RSS transformasi 974 MiB. Ekstrapolasi durasi produksi mengalikan waktu tick kanonik dengan variasi jumlah quote per bulan. Estimasi ruang kanonik mengalibrasi setiap layer dengan rasio ukuran kanonik terhadap scan Desember. Ini mengasumsikan I/O dan throughput tetap, serta belum menambahkan waktu investigasi atau retry provider.

Estimasi ruang memakai format Parquet yang benar-benar diukur. Parquet diagnostik tick memiliki schema dan partisi berbeda dari Parquet pipeline produksi, sehingga sizing untuk production perlu allowance tambahan. Trial ini tidak menjalankan full backfill.

Untuk rilis yang memenuhi kualifikasi, simpan ZIP beralamat hash dan manifest immutable di storage privat. Verifikasi checksum raw sebelum impor, layer logis dan fisik setelah rebuild, dan pertahankan provenance per versi. Profilkan ulang pada storage produksi setelah jalur unduh resmi dan hak retensi disetujui.
