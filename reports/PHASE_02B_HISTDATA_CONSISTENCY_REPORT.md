# Phase 02B-SQ · Konsistensi internal dan lintas provider

Perbandingan internal menggunakan M1 bid OHLC resmi HistData dan OHLC dari tick bid HistData. Time key adalah awal menit UTC. Pipeline mempertahankan urutan quote dengan source sequence untuk timestamp sama. Jendela memakai bulan UTC dan menghitung rasio timestamp sebagai irisan dibagi union. Harga dibandingkan dalam unit desimal file. Return close-to-close hanya dihitung untuk menit yang berurutan dan sama-sama ada.

Untuk setiap sisi OHLC, metrik merekam selisih signed HistData M1 dikurangi hasil tick, MAE, median absolut, P95, P99 dan maksimum absolut. Extreme movement disagreement memakai ambang diagnostik absolut 0,2% pada return satu menit, atau arah berbeda jika return M1 ekstrem. Perbandingan ini tidak mengubah gate penerimaan dan tidak mengubah harga. [Audit script](../scripts/qualify_histdata_pilots.py)

HistData menyatakan seluruh format bar memakai bid. Dokumentasi yang diperiksa belum mengikat produk tick dan M1 pada feed hulu, filter, sequence, atau aturan agregasi yang sama. Mintalah aturan tersebut dan konfirmasi apakah produk dapat diperlakukan setara. Simpan kedua dataset dengan identitas input terpisah. [FAQ](https://www.histdata.com/f-a-q/) · [Spesifikasi](https://www.histdata.com/f-a-q/data-files-detailed-specification/)

## Hasil pasangan internal

| Bulan UTC | Matched / union | M1 saja | Tick saja | Selisih OHLC ≥1 sisi | Korelasi return | Extreme disagreement |
|---|---:|---:|---:|---:|---:|---:|
| 2020-03 | 100.0000% | 0 | 0 | 0 | 1.00000000 | 0 |
| 2022-12 | 99.9965% | 0 | 1 | 0 | 1.00000000 | 0 |
| 2026-03 | 100.0000% | 0 | 0 | 0 | 1.00000000 | 0 |
| 2026-11 | 94.5725% | 0 | 749 | 4 | 0.99999795 | 0 |

| Bulan UTC | OHLC | MAE | Median absolut | P95 | P99 | Maks absolut |
|---|---|---:|---:|---:|---:|---:|
| 2020-03 | close | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| 2020-03 | high | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| 2020-03 | low | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| 2020-03 | open | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| 2022-12 | close | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| 2022-12 | high | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| 2022-12 | low | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| 2022-12 | open | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| 2026-03 | close | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| 2026-03 | high | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| 2026-03 | low | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| 2026-03 | open | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| 2026-11 | close | 0.000029 | 0.000000 | 0.000000 | 0.000000 | 0.314000 |
| 2026-11 | high | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| 2026-11 | low | 0.000001 | 0.000000 | 0.000000 | 0.000000 | 0.015000 |
| 2026-11 | open | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |

Selisih dihitung setelah karantina struktur M1 resmi. November 2026 memakai arsip parsial untuk kedua input. Statistik signed, jumlah pasangan, dan rincian per sisi ada di JSON. [Metrik internal dan lintas provider](PHASE_02B_HISTDATA_CONSISTENCY.json)

Ketiga pilot utama mempunyai OHLC yang sama di seluruh menit yang cocok. Desember 2022 memiliki satu menit tambahan pada tick. Ini mendukung konsistensi internal pada sampel tersebut. Hubungan feed hulu dan kesetaraan di luar sampel belum ditetapkan.

Pada November 2026, 748 dari 749 menit yang hanya teramati pada tick bertepatan dengan konflik raw M1 yang dikarantina. Menit tick tambahan adalah 13 November pukul 21:59 UTC, satu menit setelah M1 terakhir. Satu timestamp dengan konflik raw M1, 5 November pukul 23:59 UTC, masih muncul pada layer validated karena satu dari dua record sudah dikarantina ketika normalisasi menemukan penurunan waktu melintasi hari UTC. Pada menit tersebut, agregasi 664 quote tick menghasilkan low dan close yang berbeda dari bar yang tersisa. Accepted export tetap tertahan. Pada menit yang berpasangan terdapat empat perbedaan OHLC dan selisih close maksimum 0,314 dalam unit harga file. Korelasi return tinggi tetap menyisakan perbedaan ini. [Attribution dan metrik](PHASE_02B_HISTDATA_CONSISTENCY.json)

## Cross-provider validation · NOT VERIFIED

| Provider | Peran dan hasil akses 2 Desember 2026 UTC |
|---|---|
| Dukascopy | Kandidat referensi independen. Halaman resmi dan embed memuat HTTP 200. Widget yang dirender menampilkan “Widget is temporary unavailable”. Tidak ada quote yang diperoleh. [Ekspor resmi](https://www.dukascopy.com/api/data/get/historical-data-export) |
| XM/MT5 | Kandidat referensi eksekusi. Terminal berizin, server broker dan simbol aktual belum tersedia. Halaman XM meletakkan jam trading di area akun. [XM Metals](https://www.xm.com/precious-metals) · [MT5 Copy Ticks Range](https://www.mql5.com/en/docs/python_metatrader5/mt5copyticksrange_py) |
| OANDA | Referensi candle opsional. GET endpoint practice XAU_USD untuk candle M1 bid mengembalikan HTTP 401 tanpa kredensial. [Candle API](https://developer.oanda.com/rest-live-v20/instrument-ep/) |

Semua metrik independen, termasuk matched timestamps, selisih harga, korelasi return, kesepakatan volatilitas/arah, selisih spread, batas sesi dan interval missing, belum terukur. Untuk pengulangan gunakan UTC dan bid M1, bar lengkap, close-return menit berurutan, dan spread tick bid/ask hanya jika kedua sisi tersedia. Bandingkan volatilitas pada jendela dan kriteria yang sama, serta laporkan awal/akhir sesi dan interval missing setiap feed. Korelasi tinggi sendiri tidak menetapkan kesetaraan.
