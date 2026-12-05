# Phase 02B-ALT2 · Rekomendasi

**NO QUALIFIED PROVIDER.** Semua kandidat gagal memenuhi gerbang wajib kalender, hak penggunaan atau provenans. Rasio missing 0,5% belum bisa dihitung. Tidak ada kandidat dengan status PILOT QUALIFIED.

| Kandidat | File audit / byte / record fisik | Extent aktual UTC dan basis | Skor / keyakinan | Verdict dan blocker |
|---|---|---|---|---|
| Sepaul Research | 1 / 48.425.825 / 2.880.826 lintas timeframe | M1 2021-01-03 23:05 hingga 2026-10-01 14:56, bid | 59/100 / medium | TECHNICALLY PROMISING. Struktur lulus pemeriksaan dasar, hari hilang dan gap aktif belum terklasifikasi. Provenans dan kalender NOT VERIFIED, lisensi UNRESOLVED. Target penuh tidak tersedia. |
| Market Data Lab | 16 / 32.694.474 / 654.000 | Delapan pasangan bulan terpisah, batas 2020-03-01 00:00 hingga 2026-10-19 13:59, bid/ask M1 | 46/100 / medium | NOT QUALIFIED. Bar akhir pekan dan transformasi tak terjelaskan. Provenans dan kalender NOT VERIFIED, lisensi UNRESOLVED, November 2026 tidak tersedia. |
| EV Trading Labs | 1 / 1.973.929 / 70.629 | M5 2023-01-02 23:00 hingga 2023-12-29 21:55, dua sisi | 27/100 / low | BLOCKED untuk M1. Struktur M5 lulus pemeriksaan dasar, upstream/kalender dan hak data belum terverifikasi. |

Primary candle research candidate untuk QA lanjutan adalah Sepaul. Untuk target penuh, durasi dan penyimpanan C tidak dapat diestimasi dari rilis yang ada. Skenario snapshot C sekitar 3–20 detik transfer dan 107 MiB raw+Parquet. Proyeksi A, bersyarat pada terbitnya bulan yang hilang, sekitar 1,5–8 menit transfer dan 420–510 MiB. B tidak mempunyai benchmark M1 yang eligible.

Independent validation candidate belum ditetapkan. Tick execution validation candidate belum ditetapkan. Probe D mendapat skor 12/100 dengan status BLOCKED dan tanpa payload pasar. Bukti kategori, bobot dan confidence tersedia di CSV. [Skor](phase_02b_alt2/provider_scoring.csv) · [Estimasi](PHASE_02B_ALT2_PERFORMANCE_REPORT.md) · [Hak penggunaan](PHASE_02B_ALT2_LICENSE_REPORT.md)
