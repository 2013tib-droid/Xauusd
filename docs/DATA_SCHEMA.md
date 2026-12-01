# Schema historis v1

Semua waktu Arrow `timestamp[us, UTC]`. Dukascopy BI5 membawa presisi ms,
HistData tick ms dan M1 presisi menit. `source_sequence` adalah indeks record
berbasis nol di partisi raw. `raw_file_id` mengidentifikasi partisi dan SHA-256.
Timestamp yang sama dengan urutan berbeda dipertahankan.

Harga bid, ask dan spread memakai `decimal128(20,8)` dalam USD per troy ounce.
Scaling input wajib eksplisit dan desimal yang melebihi presisi schema ditolak.
Ukuran quote adalah float64 nullable dalam satuan provider. Ukuran quote, tick
volume, real traded volume dan jumlah record quote merupakan besaran berbeda.
HistData M1 membawa placeholder volume. Pipeline mempertahankan arsip asli dan
menyimpan jumlah tick serta ukuran quote sebagai null untuk feed M1 tersebut.

Candle memakai bar_start_utc, bar_end_utc, available_at_utc, provider, instrument,
timeframe_minutes, bid_open/high/low/close, ask_open/high/low/close,
spread_open/close/min/max/mean/median, tick_count, expected_m1_count,
observed_m1_count, coverage_ratio, is_complete, quality_flags, dataset_version.
Calendar atau kelengkapan yang tidak dapat ditentukan direpresentasikan dengan
null. Ask dan statistik spread nullable untuk M1 bid-only. Spread mean
dan median dibulatkan half-even ke delapan desimal; median dihitung dari paired
tick dalam interval. OHLC bid dan ask memakai agregasi independen.

Interval UTC [start, end). H4 dimulai pada 00, 04, 08, 12, 16 dan 20 UTC dan
dapat berbeda dari H4 broker. Candle berlaku setelah akhir interval plus
publication latency. Feature join menggunakan available_at_utc. Label
dataset_version mengidentifikasi rilis dan bisa berubah saat cakupan bertambah.
Uji invariansi prefix membandingkan seluruh field observasi dan availability.
