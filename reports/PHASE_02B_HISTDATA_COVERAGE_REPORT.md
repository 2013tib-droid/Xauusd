# Phase 02B-SQ · Arsip dan coverage HistData XAUUSD

**Verdict coverage historis · NOT VERIFIED.** Target adalah `[2020-01-01T00:00:00Z, 2026-12-01T00:00:00Z)`. Akses provider pada 2 Desember 2026 UTC.

## Katalog dan byte yang diperoleh

| Format | Tercantum dalam target | Diperoleh, SHA-256 dan extent diperiksa | Tercantum dan tidak diunduh |
|---|---:|---:|---:|
| M1 Generic ASCII | 17 ZIP, 6 tahunan pada 2020–2025 dan 11 bulanan pada 2026 | 10, enam tahunan dan empat bulanan | 7 |
| Tick Generic ASCII | 83 ZIP bulanan, dicek dari tujuh halaman tahun | 8, empat sampel utama/freshness dan empat partisi pendamping UTC | 75 |

Katalog yang diperiksa memuat seluruh 83 bulan berdasarkan clock arsip. Katalog mulai pada 2009. Probe terdahulu atas ZIP M1 2009 mencatat observasi pertama pada 15 Maret 2009 pukul 22:00 UTC. [Manifest probe baseline](PHASE_02B_PILOT_MANIFEST.json) Awal target pukul 00:00 UTC memerlukan bagian penutup arsip 2019 untuk M1 dan Desember 2019 untuk tick selama lima jam pertama. Kedua partisi batas itu tidak divalidasi pada qualification ini. M1 tahunan wajib diambil sebagai ZIP utuh dari situs untuk mendapatkan bulan pilot. Normalisasi/validasi penuh dibatasi pada jendela pilot. Nama web mengikuti `HISTDATA_COM_ASCII_XAUUSD_M1_{YYYY|YYYYMM}.zip` atau `HISTDATA_COM_ASCII_XAUUSD_T_{YYYYMM}.zip`. ZIP berisi satu CSV dengan pola `DAT_ASCII_XAUUSD_{M1|T}_{YYYY|YYYYMM}.csv`. [Katalog M1](https://www.histdata.com/download-free-forex-data/?/ascii/1-minute-bar-quotes/xauusd) · [Katalog tick](https://www.histdata.com/download-free-forex-data/?/ascii/tick-data-quotes/xauusd) · [Inventory dan checksum](PHASE_02B_HISTDATA_INVENTORY.json)

- M1 paling awal yang diamati dalam target pada arsip yang diperoleh adalah **2020-01-01 23:00:00 UTC**. M1 paling akhir **2026-11-13 21:58:00 UTC**. ZIP November berisi 14.631 record dan SHA-256 sama dengan laporan sebelumnya.
- Tick paling awal yang diamati adalah **2020-02-02 23:00:01.480 UTC**, dalam partisi pendamping. Observasi tick paling akhir **2026-11-13 21:59:59 UTC**. ZIP November berisi 5.142.425 record.
- Katalog dan form menyediakan kedua arsip November. Label unduh M1 menyebut satu bulan penuh, sedangkan pemindaian byte hanya menemukan observasi hingga 13 November. Halaman katalog menampilkan pembaruan 16 November. Jadwal pembaruan versi arsip web dan alasan keterlambatan masih perlu konfirmasi. Coverage aktif pada ekor bulan tetap unknown.

## Metode dan keputusan

M1 dipilih sebelum pemeriksaan harga untuk Maret 2020, November 2021, Desember 2022, Maret 2023, November 2024, Maret 2025 dan Maret 2026. Tick dipilih untuk Maret 2020, Desember 2022 dan Maret 2026. November 2026 merupakan pemeriksaan freshness, dengan M1 dan tick diperoleh melalui form resmi. Tiap pengujian menggunakan bulan UTC penuh dan ZIP pendamping untuk potongan awal yang berada di bulan lokal sebelumnya.

ZIP yang diambil mempunyai SHA-256, checksum CRC saat CSV dibaca ke EOF, ukuran ZIP/member, first/last timestamp, jumlah baris dan status. Pipeline mencatat jumlah parse dan validasi dalam jendela pilot. Jumlah raw yang dipindai mencakup ZIP tahunan atau ZIP pendamping. Semua gap yang teramati dilaporkan dengan rentang setengah terbuka dan durasi. Flag harga disimpan sebagai diagnostik retrospektif. Nilai harga asli tidak diinterpolasi atau dikoreksi. [Cakupan bulanan](PHASE_02B_HISTDATA_MONTHLY_COVERAGE.json) · [Analisis gap dan flag](PHASE_02B_HISTDATA_GAP_ANALYSIS.json) · [Manifest dataset](PHASE_02B_HISTDATA_DATASET_MANIFESTS.json)

Batas coverage tetap 0,5% per bulan dan secara keseluruhan. Pemeriksaan wajib berlaku untuk gap tak terduga minimal lima menit. Karena kalender feed belum diketahui, expected active minutes, missing active minutes, missing ratio, dan maximum unexpected gap bernilai `null`. Rentang tanpa bar tetap dapat dihitung sebagai observasi. Status akhir dataset **NOT VERIFIED** dan seluruh ekspor accepted tetap tertahan. [Kalender](PHASE_02B_HISTDATA_CALENDAR_REPORT.md)

## Temuan yang perlu dituntaskan

- **November 2021** memiliki 60 timestamp M1 yang diulang satu kali dalam rentang `2021-11-01 00:00–00:59 UTC`. Pemindaian raw mengonfirmasi payload OHLC dan placeholder volume identik di semua pasangan. Satu perpindahan mundur menandai bar duplikat pada 00:00 sebagai unsorted. Validator memasukkan perbedaan quality flag dalam pembandingan konflik, sehingga melaporkan satu kelompok konflik dan mengarantina dua baris untuk menit itu. Penyebab replay satu jam pada sumber belum diketahui. Pertahankan karantina dan audit klasifikasi duplikat sebelum promosi.
- **Maret 2023** memiliki 22.908 M1 tervalidasi dengan rentang observasi hari kerja yang lebih pendek, termasuk gap 300 menit pada 7 Maret. Validasi struktur tidak mengungkap kegagalan parser. Mintalah jadwal dan metode feed untuk bulan tersebut sebelum menyimpulkan kehilangan data atau perubahan sesi. [Kalender dan contoh gap](PHASE_02B_HISTDATA_CALENDAR_REPORT.md)
- **November 2026** memiliki gap observasi M1 24.601 menit hingga cutoff. Pemindaian raw menemukan 749 timestamp dengan OHLC berbeda, 832 baris ekstra di kelompok duplikat, dan 416 penurunan timestamp dari baris sebelumnya. Pipeline mengarantina satu baris yang mundur melintasi hari UTC sebelum validasi, lalu 1.579 baris dari 748 grup konflik. Layer validated memuat 13.051 M1. Satu dari 749 timestamp dengan konflik raw, 5 November 23:59 UTC, masih mempunyai satu bar di layer itu karena record konflik lainnya sudah dikarantina saat normalisasi. QA perlu menelusuri hubungan antarbaris yang dikarantina lintas tahap sebelum memperlakukan layer sebagai bersih. Diperlukan versi arsip yang telah ditelusuri oleh provider, data lanjutan, dan jadwal tertanggal sebelum mempertimbangkan promosi.

- **Tick November 2026** memiliki 29.326 penurunan timestamp dan 396.702 baris ekstra dengan timestamp, bid dan ask identik. Keduanya adalah temuan diagnostik pada ZIP parsial. Frekuensi dan spread di bawah mempertahankan record tersebut agar dampaknya terlihat. Distribusi November perlu ditelusuri bersama HistData sebelum mempertimbangkan penggunaan produksi.

## Hasil per bulan

### M1 resmi · kandidat pipeline

| Bulan UTC | Raw dalam jendela | Parsed | Validated | Invalid | Duplikat | Konflik pipeline | OOO | M1 teramati | Gap ≥5 menit | Gap observasi maks (menit) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2020-03 | 30.324 | 30.324 | 30.324 | 0 | 0 | 0 | 0 | 30.324 | 25 | 3.000 |
| 2021-11 | 29.905 | 29.905 | 29.844 | 2 | 60 | 1 | 1 | 29.844 | 22 | 3.136 |
| 2022-12 | 28.906 | 28.906 | 28.906 | 0 | 0 | 0 | 0 | 28.906 | 21 | 4.381 |
| 2023-03 | 22.908 | 22.908 | 22.908 | 0 | 0 | 0 | 0 | 22.908 | 124 | 3.060 |
| 2024-11 | 28.572 | 28.572 | 28.572 | 0 | 0 | 0 | 0 | 28.572 | 21 | 3.000 |
| 2025-03 | 28.972 | 28.972 | 28.972 | 0 | 0 | 0 | 0 | 28.972 | 24 | 3.000 |
| 2026-03 | 30.296 | 30.296 | 30.296 | 0 | 0 | 0 | 0 | 30.296 | 25 | 3.000 |
| 2026-11 | 14.631 | 14.630 | 13.051 | 1.580 | 831 | 748 | 416 | 13.051 | 18 | 24.601 |

### Tick · scan diagnostik bulanan

| Bulan UTC | Raw dalam jendela | Parsed | Validated | Invalid | Duplikat | Konflik pipeline | OOO | M1 teramati | Gap ≥5 menit | Gap observasi maks (menit) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2020-03 | 6.624.996 | 6.624.996 | 6.624.996 | 0 | 0 | n/a | 0 | 30.324 | 25 | 3.000 |
| 2022-12 | 3.391.139 | 3.391.139 | 3.391.139 | 0 | 0 | n/a | 0 | 28.907 | 21 | 4.381 |
| 2026-03 | 9.398.969 | 9.398.969 | 9.398.969 | 0 | 0 | n/a | 0 | 30.296 | 25 | 3.000 |
| 2026-11 | 5.142.425 | 5.142.425 | 5.142.425 | 0 | 396.702 | n/a | 29.326 | 13.800 | 11 | 24.600 |

Duplikat M1 adalah baris tambahan pada timestamp yang sama. Duplikat tick adalah baris ekstra dengan timestamp, bid dan ask identik. Tick pada milidetik yang sama dapat merupakan peristiwa berbeda dan tetap memiliki source sequence masing-masing. Jumlah timestamp dengan pasangan harga berbeda disimpan sebagai metrik terpisah. Konflik candle M1 tidak berlaku untuk identitas tick. Kolom Validated pada scan tick berarti lolos parsing dan cek harga/spread. Scan mempertahankan urutan asli sebagai source sequence, menandai urutan mundur dan menghitung agregat dengan pengurutan waktu, lalu menyimpan hasil sebagai diagnostik. Angka nol pada invalid tick terbatas pada cek parsing dan harga/spread. Statistik spread tick memakai seluruh quote tervalidasi. Frekuensi menghitung quote per menit yang teramati. OHLC invalid, timestamp misalignment, zero/negative spread, stale, anomaly count, dan distribusi lengkap tercatat di JSON. Perbedaan raw vs parsed menyertakan karantina atau record yang tidak dapat ditempatkan.

Pemindaian tick bulanan memakai DuckDB dan Parquet diagnostik sementara secara offline. Hash dicatat sebelum berkas sementara dibersihkan. Replay kandidat kanonik memeriksa format produksi dan guard secara terpisah. Kedua metode melabeli kualitas kalender sebagai tidak diketahui. [Monthly coverage](PHASE_02B_HISTDATA_MONTHLY_COVERAGE.json) · [Gap analysis](PHASE_02B_HISTDATA_GAP_ANALYSIS.json)

### Spread dan frekuensi quote tick

| Bulan UTC | Spread negatif | Spread nol | Spread median / P95 / P99 / max | Quote per menit median / P95 / P99 / max |
|---|---:|---:|---|---|
| 2020-03 | 0 | 0 | 0.364 / 1.514 / 4.214 / 17.481 | 181.000 / 531.000 / 657.000 / 846.000 |
| 2022-12 | 0 | 0 | 0.358 / 0.485 / 0.526 / 5.952 | 91.000 / 308.000 / 489.940 / 842.000 |
| 2026-03 | 0 | 0 | 0.790 / 1.354 / 2.084 / 14.980 | 271.000 / 680.000 / 820.000 / 920.000 |
| 2026-11 | 0 | 0 | 0.546 / 0.692 / 0.770 / 14.960 | 343.000 / 691.000 / 821.000 / 946.000 |
