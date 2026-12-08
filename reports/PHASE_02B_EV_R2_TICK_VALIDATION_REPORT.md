# Phase 02B-ALT2-R2 · Validasi tick Dukascopy

**NOT VERIFIED.** Dua request terarah untuk jam XAU/USD pada endpoint Dukascopy asli mengembalikan HTTP **429**, masing-masing dengan body JSON 109 byte dan rujukan ke dokumentasi Historical Price Data. Tidak ada payload tick valid atau OHLC M1 hasil rekonstruksi yang diperoleh pada kedua probe. Dokumen Dukascopy menyediakan kanal daily BI5 S3 Requester Pays. Workspace tidak memiliki identitas AWS terkonfigurasi untuk kanal tersebut. [Probe T1–T2](phase_02b_ev_r2/evidence.md#tick-dan-kalender) · [Dokumentasi Dukascopy](https://wiki.dukascopy.com/en/development/data-export/)

Arsip pilot EV M1 belum tersedia. Jumlah perbandingan tick/EV yang berhasil adalah **0** pada setiap strata.

| Strata | Bukti yang diperlukan |
|---|---|
| Acak | 64 open M1 unik dari daftar diagnostik yang diurutkan, sampling tanpa pengembalian dengan NumPy PCG64, seed 20231202. |
| Carry-forward | Tick asli dan menit sebelumnya untuk 32 kandidat pertama dari bar datar bid dan ask yang mengulang close sebelumnya dalam menit berurutan. Pisahkan kandidat dengan volume nol. |
| Extreme spread | Tick asli untuk 32 close spread terbesar dan bukti min/median/maks spread pada tick yang benar-benar berpasangan. |
| Batas sesi | Menit sebelum dan sesudah batas observasi dan jadwal, termasuk DST, weekend, settlement dan early close. |
| Unexpected gaps | Payload jam utuh untuk slot aktif yang hilang dan konteks kedua sisi gap. Masukkan peristiwa M5 3 Mei 22:00 UTC dan 3 Desember 23:25–23:40 UTC sebagai pemeriksaan terarah. |
| Pairing dan OHLC | Bukti stream bid/ask se-tick, divisor XAU/USD sesuai feed dan versi, ordering dan tie-break, serta aturan volume/pembulatan EV. |

Rekonstruksi memerlukan tick dalam `[open, open+60s)`, pengurutan milidetik dan urutan publikasi yang dapat direproduksi saat timestamp sama. Hitung first/max/min/last per sisi dari tick yang sama. Validasi spread dari pasangan tick satu record. Selisih high ask dan high bid candle tidak mengukur extreme spread intramenit. Simpan hash payload, interval yang berhasil ditransfer, versi decoder, unit harga dan jumlah tick. Tetapkan toleransi kecocokan setelah aturan presisi dan pembulatan EV diperoleh. Ketika interval kosong, pertahankan status menurut bukti kalender dan publikasi. [Dokumentasi format BI5](https://wiki.dukascopy.com/en/development/data-export/) · [Katalog EV](https://evtradelabs.com/data)
