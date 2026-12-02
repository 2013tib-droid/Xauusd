# Phase 02B-ALT · Dukascopy

Dukascopy Bank SA mendokumentasikan logam OTC berbasis harga XAU/USD spot antarbank dan menawarkan XAU/USD di platform. Sumber harga broker dan identitas dataset historis harus ditautkan ke entitas akun dan jalur ekspor yang digunakan. [Gold CFD](https://www.dukascopy.com/swiss/english/cfd/range-of-markets/gold/) · [Ketentuan perdagangan](https://www.dukascopy.com/swiss/english/forex/forex-trading-accounts/link/)

| Kanal | Hasil fase | Status |
|---|---|---|
| JForex IHistory | SDK resmi 2.13.99 merespons HTTP 200. API menyediakan getTicks, epoch ms, bid/ask/volume dan bar per sisi. SDK dapat diperoleh tanpa akun. Tidak ada sesi history terautentikasi dalam workspace ini. | Runtime BLOCKED |
| Official Historical Data Export | Produk mendokumentasikan CSV tick hingga monthly. Baseline memverifikasi widget unavailable pada dua pemeriksaan. Tidak ada bukti baru bahwa widget pulih atau bahwa payload XAU bisa diambil. | BLOCKED · baseline |
| Official S3 Historical Price Data | Bucket `cfg-public-proper-wallaby` wilayah `eu-west-1`. Listing dan GET bertanda tangan memerlukan akun AWS dengan Requester Pays. Keberadaan prefix dan objek XAU belum diuji. | BLOCKED · persetujuan biaya |

[Bukti HTTP dan SDK](phase_02b_alt/source_evidence.json) · [JForex IHistory](https://www.dukascopy.com/client/javadoc3/com/dukascopy/api/IHistory.html) · [Phase 02B requalification](PHASE_02B_SOURCE_REQUALIFICATION_REPORT.md) · [Spesifikasi S3](https://wiki.dukascopy.com/en/development/data-export/)

Dokumentasi S3 mendeskripsikan BI5 harian dengan 20 byte big-endian per record, offset ms dari awal hari UTC, ask/bid integer dan volume float. Konvensi month key berbasis nol. Contoh XAUUSD multiplier dikomentari dan tidak menjadi bukti skala. Verifikasi skala dan urutan dari tick JForex atau CSV resmi pada overlap hari yang sama, termasuk beberapa event dalam satu milidetik. Layout daily dan hourly legacy membutuhkan validasi terpisah. HTTP 503 legacy tetap bukti baseline, tanpa percobaan ulang. [Definisi format](https://wiki.dukascopy.com/en/development/data-export/) · [Probe JForex dan export](../docs/JFOREX_LOCAL_DATA_PROBE_RUNBOOK.md)

Sesi reguler XAU menggunakan 18:00 sampai 17:00 America/New_York, dengan daily break dan pemberitahuan khusus. Dokumen DST 2020, Christmas/New Year 2022 dan Thanksgiving 2026 mendukung kebutuhan aturan bertanggal. Kalender lengkap per feed masih **NOT VERIFIED**. Tidak ada permintaan ke bucket dan tidak ada spending. Estimasi S3 didasarkan pada skenario size/request, tanpa mengekstrapolasi contoh EURUSD menjadi XAUUSD. [Sesi](https://wiki.dukascopy.com/en/manuals/jforex4-desktop/trading-sessions/) · [Trading Breaks](https://www.dukascopy.com/swiss/english/marketwatch/trading-breaks-calendar/) · [Evidence historis Phase 02B](PHASE_02B_SOURCE_REQUALIFICATION_REPORT.md) · [Biaya](PHASE_02B_ALT_COST_REPORT.md)

Retensi, revisi arsip, hak backtest/signal dan redistribusi memerlukan persetujuan untuk entitas dan kanal yang dipilih. S3, Web Export dan JForex dapat membantu verifikasi format dari vendor yang sama setelah identitas terbukti. [Lisensi](PHASE_02B_ALT_LICENSE_REPORT.md)
