# Phase 05A Signal Service Specification

Service mengevaluasi setiap candle M5/M15 yang sudah tutup melalui `SignalEngine` v1 baseline. Akun eksperimen M5 dan M15 menyimpan state fitur terpisah. S01–S04 memakai aturan masing-masing dan S05 memakai arbiter v1. Ekuitas referensi akun ditetapkan independen dalam konfigurasi. Posisi aktual, fill, PnL, dan exposure broker berada di luar service.

## Kontrak keputusan

- Satu keputusan per timeframe, strategi dan candle. `signal_id` adalah SHA-256 dari manifest config, timeframe, strategy ID dan waktu open candle. Keputusan memuat BUY, SELL atau NO_TRADE. Semua keputusan berstatus `EXPERIMENTAL` dengan `historical_qualification=NOT_QUALIFIED`.
- Keputusan mencatat strategy ID, strategi pemicu jika ada, versi dan hash strategy v1, hash konfigurasi realtime, regime, sumber, dan alasan. Waktu yang dicatat meliputi candle open, candle close, ketersediaan, penerbitan, market timestamp quote terakhir, received timestamp quote dan usia quote.
- BUY atau SELL menyertakan entry reference, SL, TP, lot, risk budget, planned loss dan expiry. Nilai tersebut berasal dari approved risk plan menggunakan executable side dari close candle. Expiry dibatasi TTL, akhir sesi strategi dan deadline freshness. NO_TRADE selalu mempunyai field bracket, risk plan, dan expiry bernilai null.
- BUY/SELL membutuhkan koneksi sehat, quote fresh, circuit closed, instrumen sesuai spec v1, stream terverifikasi, news CLEAR dengan coverage, kalender open dan warmup siap. Gate kalender juga memeriksa interval entry penuh. Pada close yang tersedia setelah batas entry v1, keputusan menjadi NO_TRADE dengan `ENTRY_BOUNDARY_MISSED`.
- H1 strategi berasal dari partisi M5/M15 lengkap melalui feature engine yang sama seperti replay riset. M1 yang lengkap membentuk M5/M15/H1. H1 yang sedang terbentuk tidak dapat masuk ke fitur. Missing interval memulai kembali readiness sesuai engine v1. Closure terverifikasi mengikuti aturan reopen v1.

## Hubungan dengan replay offline

Fixture ekuivalen menggunakan bid/ask OHLC, urutan, close clock, news, kalender, parameter, dan ekuitas yang sama. Tes membandingkan trace sebelum posisi pertama dapat mengubah akun, sampai dan termasuk sinyal S01 BUY untuk M5 dan SELL untuk M15. Candle, timestamp, regime, reason codes v1, dan risk plan dibandingkan langsung. Realtime dapat menambah reason seperti `MISSING_DATA_LOCK`. Pemetaan kontrak adalah LONG → BUY dan SHORT → SELL.

Offline `Replay` menjalankan risk check kedua dengan quote next-open, simulasi fill, posisi berjalan, exit, dan perubahan ekuitas. Realtime menyajikan referensi close candle, freshness dan expiry, serta selalu memakai ekuitas eksperimen tetap. Clock yang lewat dari entry boundary dapat menutup jalur BUY/SELL meskipun fixture offline mempunyai close tepat waktu. Kebijakan tersebut mempertahankan penolakan entry boundary v1. MT5 polling dan mode historis tidak memenuhi prasyarat untuk pembandingan ini.
