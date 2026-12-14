# Phase 03B — Laporan pengujian

Pengujian lokal menggunakan Python 3.12.14, Node 24.22.3, dependensi legacy yang dipatok di `requirements-data.txt`, validator JSON Schema 4.26.0, dan zona IANA dari paket tzdata. Workflow menjalankan Python 3.12 dan Node 22.

| Pemeriksaan | Hasil lokal |
| --- | --- |
| Tes Phase 03B | 56 lulus, termasuk validasi JSON Schema |
| Regresi Python baseline dan ALT2 | 208 lulus. Total dengan Phase 03B 264 lulus. |
| Regresi dan paritas JavaScript legacy | 48 kasus eksekusi manual, 14 konfigurasi invalid, 2 annualization, 4 precision boundary, dan 9 golden cases dengan 420 trade sintetis pada 30.000 bar. |
| Reproduksi fixture legacy | Byte-identik pada `web/tests/`. |
| Guard raw dataset, file engine/qualification, dan static Pages build | Lulus. |
| Registry perbandingan | 70 replay, yaitu lima strategi × dua timeframe × tujuh skenario. |

Suite Phase 03B mencakup perhitungan tangan EMA/ATR/ADX, paritas recurrence EMA legacy, band populasi Bollinger, Donchian eksklusif, penyebut trailing ATR, ambang rezim, tren bullish/bearish, ranging, breakout dan wick false breakout, partisi H1 as-of, candle hilang/stale/incomplete, jam DST musim semi dan gugur, boundary sesi, spread close/open, gate berita, batas posisi, sizing, level aktual, gap stop/target, SL/TP serentak, deadline 120 menit, ketiadaan fill dari data hilang, prefix invariance, dan replay identik. Unit arbitrase mencakup kandidat arah berlawanan. Kasus tersebut memeriksa kontrak arbitrase secara langsung karena dua aturan breakout saat ini sama-sama membutuhkan pergerakan close dalam arah breakout.

## Keputusan sintetis

`L` dan `S` masing-masing berarti satu sinyal long dan short yang melewati gate saat signal. `—` berarti tidak ada sinyal actionable. Hasil di bawah sama pada M5 dan M15 kecuali pada sel bertanda khusus. Sumber S05 ditulis di dalam tanda kurung.

| Fixture | S01 | S02 | S03 | S04 | S05 |
| --- | --- | --- | --- | --- | --- |
| Bullish reclaim | L | — | — | L M5, L+S M15 | L (S01) |
| Bearish reclaim | S | — | — | S M5, L+S M15 | S (S01) |
| Bollinger reentry | — | L | — | S | L (S02) |
| Donchian expansion sebelum London | — | S | L | — | L (S03) |
| Wick-only | — | — | — | — | — |
| London expansion dengan kontraksi | — | S | L | L | L (S03, prioritas atas S04) |
| London expansion tanpa kontraksi | — | S | — | L | L (S04) |

Sinyal S02 yang muncul setelah shock pada fixture ekspansi memakai ADX H1 yang masih ranging. S05 memilih rule ekspansi pada shock dan dapat memiliki posisi yang masih terbuka ketika kandidat S02 muncul kemudian. Kelima strategi direplay di akun terpisah dengan fixture yang sama. Hitungan tersebut menggambarkan perilaku aturan dan gating software. Posisi akhir dicatat di registry dan tidak ditutup secara paksa.

Hash konfigurasi default adalah `6779bd7d4fefd41ed345f353bce7e1ab512c00783c73e7515e2435714eac6ad2`. Bukti untuk SHA yang diuji disimpan dalam artefak workflow sebagai `candidate.sha` dan `experiment-registry.json`. [GitHub Actions Phase 03B](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-03b.yml?query=branch%3Acodex%2Fphase-03b-strategy-framework)

Regresi baseline mengeluarkan warning deprecation Pandas untuk `dayofweek` dan konversi array timezone-aware pada kode legacy.
