# Phase 02B-ALT · Pilot dan quality gates

Data root ALT privat dan di luar checkout. Delapan jendela availability 14:00–15:00 UTC ditetapkan sebelum request target. Tanggal berurutan adalah 9 Mar 2020, 8 Nov 2021, 27 Des 2022, 13 Mar 2023, 4 Nov 2024, 10 Mar 2025, 9 Mar 2026 dan 30 Nov 2026. Pemilihan mencakup awal pandemi, hari kerja pasca-DST, pascalibur Desember, periode gap HistData Maret 2023 dan edge cutoff. Seluruh bulan tersebut telah didaftarkan. Jika akses berhasil, prioritas bulan penuh pertama adalah Maret 2023, lalu Desember 2022 untuk hari libur dan November 2026 untuk kelengkapan terbaru. [Jendela, status dan hash pra-spesifikasi](phase_02b_alt/pilot_inventory.json)

| Kanal | Yang benar-benar diukur | Keputusan pilot |
|---|---|---|
| XM/MT5 | Linux dan tidak ada terminal Windows XM yang terhubung | Delapan jam dan semua bulan BLOCKED. Script diuji dengan record sintetik. |
| Dukascopy JForex | SDK resmi HTTP 200 dan probe compile | Delapan jam dan semua bulan BLOCKED tanpa akses terminal. |
| Dukascopy Web Export | Widget unavailable pada laporan baseline | Semua BLOCKED. |
| Dukascopy S3 | Dokumentasi resmi terbaca. Requester berbayar | Semua BLOCKED. |
| OANDA v20 | Kueri availability pertama mendapat 401 | Tujuh jendela dan semua bulan BLOCKED. Tidak ada pengulangan request tanpa token. |
| FXCM | Daftar XAU/USD M1 ForexConnect terbaca, katalog unduhan bebas mengecualikan gold | Semua BLOCKED tanpa akses akun atau sample berizin. |
| Massive | Kueri availability pertama mendapat 401 | Tujuh jendela dan semua bulan BLOCKED, ditambah sparsity yang didokumentasikan. |
| Twelve Data | Kueri availability pertama mendapat 401 | Tujuh jendela dan semua bulan BLOCKED tanpa key. |
| HistData | Gunakan delapan bulan M1 teramati yang diwarisi dari baseline, dengan hash arsip pada inventory lama | COMPARISON ONLY, blokir acceptance. Probe satu jam baru belum dijalankan. |

HTTP 401 mengukur kendala autentikasi. Tidak ada baris pasar ALT yang diterima. Metadata respons dan SHA-256 publik tersedia untuk audit. Untuk HistData, jumlah dan extent bulanan merujuk layer teramati dalam audit SQ. November 2026 berakhir pada 13 November 21:58 UTC untuk M1 dan 21:59:59 UTC untuk tick pada presisi extent inventaris. Gap ekor M1 adalah 24.601 menit hingga cutoff. Di Maret 2023 salah satu gap intraday berlangsung 7 Maret 19:00 sampai 8 Maret 00:00 UTC, dengan 124 observasi run minimal lima menit dalam bulan tersebut. Waktu absen belum memiliki atribusi kalender. [Coverage CSV](phase_02b_alt/coverage.csv) · [Bukti HTTP](phase_02b_alt/source_evidence.json) · [Audit gap HistData](PHASE_02B_HISTDATA_CALENDAR_REPORT.md)

## Quality gates

| Gate | Acceptance |
|---|---|
| Monthly dan overall missing ≤0,5% | NOT VERIFIED. Denominator aktif setiap feed belum terverifikasi dan semua rasio `null`. |
| Selang tak terduga ≥5 menit | Diperiksa terhadap kalender teratribusi. Gap store baseline dapat diinventarisir, closure/expected belum dapat diputuskan dari data kosong. |
| Zero critical structural errors, invalid OHLC, negative spread, conflicting accepted candles, timestamp ambiguity | Tidak ada dataset ALT yang mencapai acceptance. Raw HistData November memiliki 749 timestamp konflik. |
| Zero lookahead leakage | Gate perlu divalidasi pada derived datasets berizin. Tetapkan candle tersedia setelah interval berakhir. Tunda fitur sampai bar tersedia. |
| Zero silent provider substitution | Tidak ada substitusi atau concatenation feed. Pertahankan scope provider, kanal, entitas, account/tier, instrument dan price basis. |
| Deterministic rebuild, verified raw checksum, complete provenance | Data pasar ALT belum diperoleh. Hash respons HTTP adalah bukti akses. HistData mewarisi raw checksum dan bukti replay lama. |
| Feed-specific calendar | NOT VERIFIED untuk seluruh kandidat. |

Setelah mendapatkan sampel resmi, bekukan raw bytes dan hash. Simpan entitas, server/account tier, instrument dan mode chart, request UTC, schema/precision, ETag atau source version (jika ada), waktu download, dan aturan sesi bertanggal. Uji koherensi timestamp/urutan, OHLC dan bid/ask langsung pada raw. Pisahkan duplikat identik dan bentrok payload, pertahankan jejak lintas tahap dan order sumber yang tersedia. Agregasikan bid tick/Native M1 bid ke bucket UTC setengah terbuka M5, M15, H1 dan H4, dengan first/high/low/last sesuai urutan. Tandai bucket parsial dan validasi cakupan sebelum acceptance. Jangan isi menit hilang. Rebuild dua kali dengan paket dan versi input yang sama. Cocokkan hash layer dan provenance.

## Known baseline defects

- **QA-SQ-02**. Di November 2021, 60 extra rows OHLC identik pada audit payload. Validator dapat melabeli konflik karena perbandingan quality flags. Attribution harus dibuat dari raw, terpisah dari flags normalisasi.
- **QA-SQ-03**. Pada 5 Nov 2026 23:59 UTC, satu record konflik terkunci di tahap normalisasi dan record yang berselisih bisa tersisa di validated. Audit raw melihat 749 timestamp berbeda OHLC. Hitungan 748 sesudah tahapan awal dan angka 749 raw menjawab pertanyaan berbeda. Konflik raw adalah temuan provider, kelolosan record ke validated adalah temuan pipeline. Ulangi verifikasi acceptance setelah revisi SQ-R disetujui. [Konsistensi baseline](PHASE_02B_HISTDATA_CONSISTENCY_REPORT.md) · [Handoff SQ](PHASE_02B_SQ_QA_HANDOFF.md)

## Perbandingan lintas penyedia

**NOT VERIFIED.** HistData M1 versus agregasi tick HistData merupakan uji internal feed. Tidak ada dua dataset XAUUSD target berbeda yang tersedia dengan timestamp dan basis bid yang dapat dicocokkan.

Pada review berikutnya, pakai UTC minute opens dan bid OHLC yang terverifikasi untuk kedua feed. Laporkan matched ratio `|A ∩ B| / |A ∪ B|`, hitungan one-sided dan interval perselisihan per sesi. Laporkan MAE tiap kolom OHLC, median/P95/P99 selisih absolut close USD/oz, serta korelasi dan arah log return pada pasangan menit berurutan. Hitung realized volatility `sqrt(sum(r²))` per sesi pada support bersama, dan extreme disagreement pada `|r|` di atas P99 gabungan, dengan P99 dan flags dilaporkan. Gunakan hanya paired bid/ask tick yang valid untuk distribusi spread per feed. Bandingkan batas sesi dan hari libur memakai bukti resmi feed masing-masing. Jelaskan basis, count dan outlier agar korelasi tidak disalahartikan sebagai equivalence. Tidak ada metrik diisi dari source substitution atau candle ask-minus-bid.
