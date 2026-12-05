# Phase 02B-ALT2-Q · Konsistensi

Cross-source M1 Sepaul–EV **NOT VERIFIED**. Tidak ada pilot EV M1 terautentikasi yang dapat dipakai, sehingga overlap, selisih OHLC, return, volatilitas, gap, session boundaries dan extreme disagreement belum diukur. Bukti publik belum menetapkan independensi kedua feed. [Laporan akses EV](PHASE_02B_ALT2Q_EV_ACCESS_REPORT.md)

Untuk validasi jika pilot tersedia, cocokkan UTC bar-open dan gunakan bid Sepaul dengan bid EV. Ukur exact match dan distribusi selisih OHLC pada intersection, return log satu menit dengan kontinuitas di kedua feed, realized volatility pada sampel yang sama, dan Jaccard timestamp. Kelompokkan interval satu sisi serta bandingkan transisi sesi dengan kalender efektif masing-masing feed. Selidiki ekor pergerakan dalam kedua seri, termasuk 29 Januari 2026 jika data sah untuk tanggal itu tersedia. [Laporan Sepaul](PHASE_02B_ALT2Q_SEPAUL_REPORT.md)
