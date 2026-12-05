# Phase 02B-ALT · Matriks penyedia XAUUSD

**NO QUALIFIED PROVIDER.** Evaluasi mencakup 2020-01-01 00:00 UTC sampai 2026-12-01 00:00 UTC eksklusif. Ambang teknis adalah paired bid/ask tick atau minimal M1 bid OHLC untuk riset candle M5/M15. H1 dan H4 diturunkan dari feed yang sama. [Verdict](PHASE_02B_ALT_RECOMMENDATION_REPORT.md)

| Kanal | Produk dan price basis | Coverage yang dapat dipertanggungjawabkan | Poin | Confidence |
|---|---|---|---:|---|
| Dukascopy JForex | SWFX spot-metal CFD, paired tick pada API | SDK diunduh. Data akun belum diuji | 52 | Sedang/rendah |
| FXCM ForexConnect / Pro | Gold CFD OTC, M1 XAU/USD didokumentasikan | 2009-02-24 awal M1 menurut katalog. Arsip free tidak mencakup gold | 48 | Sedang/rendah |
| XM/MT5 | Gold CFD XM, mode M1 dan spesifikasi bergantung simbol akun | Runtime Windows dan server XM belum tersedia | 45 | Rendah |
| HistData | Generic ASCII M1 bid dan tick bid/ask | Delapan bulan SQ. Observasi terakhir 13 Nov 2026 dengan 749 konflik M1 Nov | 44 | Sedang/rendah |
| OANDA v20 | Gold CFD dan M1 bid/ask/mid terpisah | Gold ada pada contoh divisi SG. Request kontrol HTTP 401 | 44 | Rendah |
| Massive | Spot C:XAUUSD, paired BBO dan bid OHLC | Vendor menyatakan sparse Jan 2021–Agu 2025. Kontrol HTTP 401 | 41 | Sedang/rendah |
| Dukascopy S3 | Daily BI5, paired ask/bid integer | Bucket didokumentasikan. Prefix XAU belum dibuktikan | 38 | Rendah |
| Dukascopy Web Export | CSV ekspor generik | Widget unavailable pada Phase 02B. Belum ada payload XAU | 34 | Rendah |
| Twelve Data | Commodity Aggregate gold spot, default mid | Rentang komoditas mulai 9 Jan 2020 menurut katalog. Hak dan basis data M1 XAU belum diuji | 31 | Rendah |

Rincian setiap kanal mencakup entitas, produk, metode quote, extent aktual dan klaim extent, granularitas, precision/timezone, sesi/libur/DST, kebijakan revisi, limit, akses bulk, hak, harga dan estimasi akuisisi. Nilai `null` berarti belum diketahui. API/produk terdokumentasi adalah klaim produk sampai observasi target berhasil. Status HTTP, hash respons, dan temuan HistData yang terikat baseline adalah bukti observasi. Skor dan analisis kecocokan adalah penilaian. Channel Dukascopy dinilai terpisah untuk akses, namun tidak dihitung sebagai penyedia independen. [Matriks JSON](phase_02b_alt/provider_matrix.json) · [Bukti sumber](phase_02b_alt/source_evidence.json)

Skor tiap kategori memakai bobot coverage 25, integritas 20, kalender 15, hak 15, granularitas 10, reproduksibilitas 5, kedekatan eksekusi 5 dan akses/biaya 5. Evidence kategori yang tidak memadai dibatasi 60% dari bobot. Confidence per kategori dan bukti yang masih kurang tersedia untuk audit. Nilai tinggi tidak menghapus hard blocker. [Skor CSV](phase_02b_alt/provider_scoring.csv) · [Biaya CSV](phase_02b_alt/cost_estimate.csv)
