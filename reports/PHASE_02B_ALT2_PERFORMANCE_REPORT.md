# Phase 02B-ALT2 · Kinerja akuisisi

| Kandidat | Transfer eligible | Laju MiB/s | Baca/dekompresi | Parse | Validasi | Parquet ZSTD | Rasio expanded/Parquet |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 31,18 MiB / 10,14 s | 3,08 | ~0,02 s | ~0,31 s | 15,38 s | 10,57 MiB | 2,95× |
| B | 1,88 MiB / 0,61 s | 3,09 | ~0,04 s | ~0,22 s | 2,39 s | 2,34 MiB | 3,71× |
| C | 46,18 MiB / 4,13 s | 11,18 | ~1,18 s | ~1,62 s | 63,06 s | 60,46 MiB | 2,93× |

Pengukuran dilakukan di satu proses audit Python. `processing.json` memberikan durasi per arsip termasuk penulisan Parquet diagnostik. RSS puncak proses gabungan diukur di Linux dan dicatat pada `audit_run.json`. B M5 dan C memakai kompresi jaringan gzip dan ZIP. A ditransfer sebagai CSV polos. Ukuran Parquet B mencakup dua penyimpanan diagnostik sisi OHLC. D tidak memiliki payload pasar yang dapat dibenchmark.

| Skenario estimasi | Download low / base / high | Waktu unduh low / base / high | Proses low / base / high | Raw + Parquet low / base / high |
|---|---:|---:|---:|---:|
| A, proyeksi 83 pasang, jika bulan yang belum tersedia terbit | 315 / 345 / 370 MiB | 1,5 / 3 / 8 menit | 90 / 160 / 300 detik | 420 / 465 / 510 MiB |
| C, snapshot aktual yang dapat diunduh | 46,18 MiB | 3 / 5 / 20 detik | 50 / 70 / 120 detik | ~107 MiB |

Estimasi A memproyeksikan ukuran pasangan per bulan penuh, variasi antarfile dan reserve untuk request lambat. C hanya memiliki satu snapshot. Ukuran target 83 bulan C tidak dapat diperkirakan secara andal karena ujung target tidak diterbitkan. M5 B dan respons kosong D tidak mendukung estimasi M1 atau tick 83 bulan yang dapat dipertanggungjawabkan. [Unduhan](phase_02b_alt2/download_benchmark.csv) · [Proses](phase_02b_alt2/processing.json) · [RSS](phase_02b_alt2/audit_run.json)
