# Phase 02B · Bukti kualifikasi sumber

Pemeriksaan 2026-12-01 UTC. [Metode dan sumber resmi](../docs/DATA_SOURCE_QUALIFICATION.md).

| Provider | Bukti aktual | Hasil |
|---|---|---|
| Dukascopy | BI5 XAUUSD `2024/10/04/14h_ticks.bi5` dan `2026/00/07/14h_ticks.bi5` sama-sama HTTP 503, masing-masing 91 byte dengan pesan upstream timeout. Widget HTTP 200, 5.922 byte HTML, iframe menampilkan `Widget is temporary unavailable` dalam dua pemeriksaan. | Primer belum qualified. Tidak ada tick valid, sehingga pilot minggu lainnya dan verifikasi skala BI5 belum dilakukan. |
| HistData | Empat arsip bid M1 dan satu arsip tick bid/ask melalui form Generic ASCII. Dua arsip M1 tambahan memverifikasi batas awal/akhir arsip yang tercantum saat pemeriksaan. | Layak sebagai bukti pilot pembanding. Jadwal historis belum qualified. |
| MT5/XM | Spesifikasi Python MT5 dan situs Gold XM diperiksa. Terminal XM berizin belum tersedia pada sesi ini. | Belum qualified. |
| OANDA | GET endpoint practice XAU_USD M1 tanpa token, HTTP 401, 65 byte. | Data asli tidak diperoleh. |

## Sampel HistData

Empat window UTC tujuh hari memakai M1 2020-03-08 hingga 2020-03-15
(volatilitas Maret dan DST AS), 2022-12-25 hingga 2023-01-01
(akhir tahun/libur), 2024-11-03 hingga 2024-11-10 (DST AS),
dan 2026-03-08 hingga 2026-03-15 (DST AS). Window 2026 juga diuji dengan
tick. Pemeriksaan menunjukkan UTC−05:00 tetap untuk timestamp HistData.
Data riil berasal dari ZIP provider. Angka penerimaan coverage memerlukan
kalender provider yang belum tersedia.

Listing M1 XAUUSD mencantumkan 2009 sebagai partisi paling awal dan
November 2026 sebagai partisi terbaru saat pemeriksaan. ZIP 2009 memuat
276.109 data dengan timestamp UTC pertama **2009-03-15 22:00**. ZIP November
2026 memuat 14.631 data dengan timestamp UTC terakhir **2026-11-13 21:58**.
Ini adalah batas pada arsip M1 yang diuji, bukan jaminan ketersediaan tick
atau klasifikasi gap November. Pilot tick memverifikasi satu arsip Maret 2026.

[Manifest pilot](PHASE_02B_PILOT_MANIFEST.json) berisi URL dan status HTTP,
ukuran, checksum, jumlah record, first/last timestamp, serta hasil validasi
per sampel. [Laporan kualitas](PHASE_02B_DATA_QUALITY_REPORT.md) berisi
observasi window, karantina dan interval yang belum dapat diklasifikasi.

## Retrieval dan reproduksi

Arsip asli tetap privat karena hak redistribusi belum terverifikasi.
Untuk unduh manual, buka `listing_url` pada manifest, pilih link unduh yang
tersedia, simpan ZIP dengan `filename` pada manifest, lalu replay dengan
checksum yang dicatat. QA juga dapat memakai bentuk retrieval berikut.

```sh
python -m pip install -r requirements-data.txt
python -m scripts.replay_historical_pilot --data-root /tmp/xau-qa-private --retrieve
python -m scripts.replay_historical_pilot --data-root /tmp/xau-qa-replay --raw-directory /path/private/zips
```

Pilih satu window dengan `--sample 2026-dst-m1`. Retrieval memakai formulir
publik dengan rate limit dan menghentikan replay saat byte tidak sesuai
checksum. Jika provider merevisi ZIP, simpan perubahan sebagai evidence
terpisah dan buat versi dataset baru. Instruksi perbaikan kualifikasi primer
ada di [dokumen sumber](../docs/DATA_SOURCE_QUALIFICATION.md).
