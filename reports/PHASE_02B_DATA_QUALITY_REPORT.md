# Phase 02B · Kualitas data historis

**Historical dataset acceptance — NOT VERIFIED.** Data primer Dukascopy belum tersedia.
Cutoff permintaan eksklusif 2026-12-01 00:00 UTC, mulai 2020-01-01 00:00 UTC.

HistData dinilai sebagai pembanding. Setiap baris di bawah hanya window tujuh hari.

| Window pilot HistData | UTC observasi M1 pertama – akhir terakhir | M1 | Invalid | Duplikat | Diagnostik | Spread |
|---|---|---:|---:|---:|---:|---|
| 2020-volatility | 2020-03-08T22:01:00+00:00 – 2020-03-13T21:00:00+00:00 | 6,891 | 0 | 0 | 6 | Unavailable |
| 2022-holiday | 2022-12-26T23:00:00+00:00 – 2022-12-30T21:58:00+00:00 | 5,513 | 0 | 0 | 10 | Unavailable |
| 2024-dst | 2024-11-03T23:00:00+00:00 – 2024-11-08T22:00:00+00:00 | 6,900 | 0 | 0 | 3 | Unavailable |
| 2026-dst-m1 | 2026-03-08T22:00:00+00:00 – 2026-03-13T21:00:00+00:00 | 6,839 | 0 | 0 | 9 | Unavailable |
| 2026-dst-tick | 2026-03-08T22:00:00+00:00 – 2026-03-13T21:00:00+00:00 | 6,839 | 0 | 0 | 267 | P50 0.7100 · P95 0.8400 · P99 1.8089 |

ZIP tick Maret berisi 9,471,352 quote. Replay window memvalidasi 1,658,593 quote.

Spread percentiles memakai spread close M1 dalam USD per troy ounce. Statistik
retrospektif tidak dipakai untuk membangun candle atau fitur strategi.

Kelima window memiliki 10.080 menit tanpa jadwal terverifikasi. Expected
active minutes dan persentase missing untuk seluruh window tidak diketahui.
JSON menyimpan nol untuk jumlah menit yang dapat diverifikasi aktif serta
null untuk missing ratio. CSV membiarkan field acceptance coverage terkait
kosong. Gaps dengan jadwal unknown dicatat untuk investigasi ≥ 5 menit
tanpa penetapan outage atau closure. Tidak ada bulan penuh yang dinilai
terhadap batas 0,5%. November 2026 hanya diprobe untuk timestamp extent.

Dukascopy, MT5/XM dan OANDA belum memiliki dataset pilot yang bisa dihitung.
Tidak ada perbandingan antar-provider riil. DuckDB comparison diuji dengan
fixture. Ketiganya berstatus NOT VERIFIED.

Lihat [JSON](PHASE_02B_DATA_QUALITY_REPORT.json) untuk ukuran dan checksum
file, jam gap, observasi bulanan/tahunan dan hasil replay. Scope bulanan dan
tahunan hanya merangkum window yang dipilih. [Coverage CSV](PHASE_02B_COVERAGE_REPORT.csv).
