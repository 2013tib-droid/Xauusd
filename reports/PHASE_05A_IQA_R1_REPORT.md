# Phase 05A-IQA-R1 · Laporan implementasi

Phase 05A-IQA mendapati 24/24 percobaan dengan publication delay positif ditolak oleh persyaratan boundary v1. R1 menguji kontrak eksekusi alternatif pada fixture sintetis BUY S01/M5 dan SELL S01/M15 yang memakai strategi v1. Kandidat memakai branch `codex/phase-05a-latency-v2` di atas `ab2088d19e04b28b1681a8c781c6e58a0d9636ba`. [IQA awal](PHASE_05A_IQA_TEST_REPORT.md)

- Heartbeat watermark memisahkan penutupan pasar dari ketersediaan bar. Quote awal yang sudah diterima sebelum publikasi tidak pernah dipakai untuk entry.
- Arah setup dipublikasikan terpisah dari eligibility. Quote pertama yang datang dalam event order dan window 5 detik diuji dengan calendar/news point in time, kesehatan feed, spread, drift, dan risk. Anggaran, bracket serta ukuran lot dihitung ulang terhadap quote itu.
- Offline replay, realtime fixture transport dan restart SQLite mengonsumsi event yang sama melalui `ProcessorV2`. Versi kontrak dan hash konfigurasi dikaitkan dengan eksperimen, signal, manifest, audit serta respons data API.
- Pada mock dashboard, `PENDING` dan `ELIGIBLE` adalah state yang berbeda. Plan historis dapat tetap terlihat setelah expiry, sementara referensi tervalidasi berhenti tampil.
- Strict execution v1 tersedia di CLI default dan API v1. Pemeriksaan freeze memvalidasi baseline riset serta membatasi perubahan dari baseline IQA ke empat titik integrasi v2.

Kebijakan harga menggunakan kesamaan sisi bid/ask terhadap penutupan. Contoh positif dalam matriks memakai harga yang memenuhi kebijakan itu. Spread yang melebar, drift dan risk budget yang gagal tetap dapat menolak signal walaupun latensi berada dalam batas. Readiness ini mencakup mock sintetis. Koneksi broker, kualifikasi historis dan profitabilitas belum diverifikasi.

[Spesifikasi dan perbandingan v1/v2](../docs/PHASE_05A_LATENCY_V2_SPEC.md) · [Matriks latensi](PHASE_05A_IQA_R1_TEST_REPORT.md) · [Resolusi](PHASE_05A_IQA_R1_RESOLUTION_REPORT.md)
