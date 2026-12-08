# Phase 02B-ALT2-R2 · Validasi lintas sumber

**EV M1 versus Sepaul M1: NOT VERIFIED.** Snapshot Sepaul berhasil diunduh dan cocok dengan SHA-256 publik. Filter tahun UTC menghasilkan **351.961** candle bid M1 unik dan berurutan, dari 2 Januari 2023 23:01 hingga 29 Desember 21:57 UTC. Tanpa ZIP EV, intersection, Jaccard, harga, return, volatilitas dan sesi untuk M1 tidak dapat dihitung. Sepaul menyatakan broker dianonimkan. Independensi feed tetap **NOT VERIFIED**. [README Sepaul](https://github.com/sepaulresearch/market-datasets/blob/8a133f5bf704babc4633ed76afb4e9a85aa184ae/README.md) · [Checksum publisher](https://github.com/sepaulresearch/market-datasets/blob/8a133f5bf704babc4633ed76afb4e9a85aa184ae/CHECKSUMS.sha256)

## Kontrol aktual EV M5 publik versus Sepaul M5 native

| Metrik | Nilai |
|---|---:|
| Bar EV / Sepaul | 70.629 / 70.540 |
| Intersection / union | 70.501 / 70.668 |
| Hanya EV / hanya Sepaul | 128 / 39 |
| Jaccard | 99,7637% |
| Sampel log return bertetangga | 70.239 |
| Pearson correlation | 0,997228 |
| Realized volatility EV / Sepaul | 0,126804 / 0,126325 |
| Perbedaan arah dengan salah satu absolute log return >2% | 0 |

Timestamps dicocokkan pada grid open UTC secara eksak tanpa tolerance waktu atau imputasi. OHLC memakai bid. Pearson dan realized volatility dihitung pada pasangan log return close-to-close dengan kedua timestamp sama-sama hadir dan berselisih satu bucket. Realized volatility adalah akar jumlah kuadrat return tanpa annualisasi. [Ringkasan JSON](phase_02b_ev_r2/diagnostic_summary.json)

| Deviasi absolut USD | MAE | P50 | P95 | P99 | Maksimum |
|---|---:|---:|---:|---:|---:|
| Open | 0,1658 | 0,159 | 0,254 | 0,306 | 22,737 |
| High | 0,1584 | 0,153 | 0,236 | 0,276 | 4,634 |
| Low | 0,1727 | 0,165 | 0,253 | 0,306 | 20,771 |
| Close | 0,1649 | 0,159 | 0,246 | 0,290 | 4,442 |

Open dan low ekstrem terjadi pada 3 Mei 2023 22:00 UTC, masing-masing EV minus Sepaul −22,737 dan −20,771 USD. Selisih return terbesar pada pasangan bertetangga terjadi 3 Desember 23:40 UTC, sekitar −0,320% EV dan −0,099% Sepaul. Penyebab dan feed yang tepat belum terverifikasi. Pada 309 hari UTC dengan observasi kedua feed, open bucket pertama sama pada 258 hari dan open bucket terakhir sama pada 308 hari. Pada 257 sesi observasi dengan acuan 18:00 New York, bucket pertama sama pada 205 sesi dan bucket terakhir sama pada 249 sesi. Offset EV minus Sepaul berkisar −60 sampai 0 menit untuk awal dan −90 sampai +75 menit untuk akhir. JSON memuat kuantil offset, deviasi bertanda, dan timestamp perbedaan terbesar. [Ringkasan JSON](phase_02b_ev_r2/diagnostic_summary.json)

Gate kualitas pilot tetap terbuka. Kontrol memakai seri M5 yang diterbitkan masing-masing provider dan sifat agregasi dapat menyembunyikan perbedaan tingkat M1. Kemiripan harga dan overlap waktu tidak mengidentifikasi pemasok likuiditas, broker atau asal feed Sepaul. [Katalog EV](https://evtradelabs.com/data) · [Metodologi Sepaul](https://github.com/sepaulresearch/market-datasets/blob/8a133f5bf704babc4633ed76afb4e9a85aa184ae/README.md)
