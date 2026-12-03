# Phase 05A Market Data Specification

## Adapter dan identitas

Kontrak `MarketDataAdapter` mendefinisikan `connect()` yang mengembalikan spesifikasi instrumen, `events(stop)` yang mengalirkan peristiwa, `historical_warmup(request)`, dan `close()`. Identitas sumber berupa provider, simbol persis dari provider, dan instrumen kanonik XAUUSD. Metadata mencakup ukuran kontrak, ukuran tick, batas dan langkah lot, mata uang quote, provenance sintetis dan status verifikasi stream. Transport melaporkan CONNECTING, CONNECTED, DISCONNECTED dan STOPPED. Quote sah dan heartbeat memperbarui pulse koneksi.

| Adapter | Sumber dan perilaku |
| --- | --- |
| `MockMarketDataAdapter` | Quote deterministik dari candle fixture riset yang dihasilkan kode. Mendukung sumber fixture M5 atau M15. |
| `RecordedSyntheticAdapter` | Merekam ulang dokumen saat diterima, termasuk sequence, heartbeat, dan out-of-order. CLI memuat [fixture bawaan](../examples/phase_05a/synthetic-events.v1.json). Penanda `GENERATED_SYNTHETIC_FIXTURE` adalah kontrak fixture dengan caller. |
| `MT5ReadOnlyAdapter` | Kandidat snapshot. Import `MetaTrader5` ditunda sampai connect. Menggunakan `initialize`, `symbol_info`, `terminal_info`, `symbol_info_tick` dan `shutdown`. Caller memberi simbol persis dari terminal yang sudah tersedia. Polling snapshot dapat melewatkan tick. Stream berstatus unverified, kalender dan berita default unknown, dan warmup historis dinonaktifkan. |

Warmup provider pada fase ini hanya menerima rentang fixture sintetis dan mengembalikan quote dengan waktu pasar dan waktu terima sebelum akhir rentang. Jalur ingest menghangatkan fitur dari close yang benar-benar terkumpul. CLI tidak menerima path dataset historis. Pada lingkungan yang sudah mempunyai terminal MT5 kompatibel, jalur opt-in adalah `python -m xauusd.realtime mt5 --db /path/local/candidate.sqlite3 --symbol "$MT5_SYMBOL"`. Nilai `MT5_SYMBOL` harus berasal dari terminal pengguna. Pengujian MT5 menggunakan stub; konektivitas broker belum terbukti.

## Pembentukan candle

- Semua waktu internal UTC, dengan interval setengah terbuka `[open, close)`. Quote memuat `market_at` yang menentukan bucket dan `received_at` yang menentukan kapan data tersedia. Timestamp naive, crossed quotes, harga nonfinite dan waktu terima sebelum waktu pasar ditolak.
- Watermark adalah batas menit terakhir yang sudah dilewati oleh quote atau heartbeat. Di batas close, candle lama diselesaikan sebelum quote menit baru masuk OHLC. `available_at` adalah waktu pemrosesan event pemicu. Waktu tersebut dapat lebih akhir dari close; engine tidak diberi close yang dimundurkan waktunya.
- Ketika tersedia, event identity memakai provider, simbol, market timestamp dan sequence opaque. Jika sequence absen, pasangan harga berperan sebagai pembeda. Retransmisi menjaga waktu terima commit pertama. Sequence dengan harga berbeda pada identitas sama dicatat sebagai insiden. Untuk timestamp sama, pengurutan memakai nilai sequence string lalu key stabil.
- Quote out-of-order dapat memperbaiki OHLC hanya pada menit yang masih terbuka. Quote lintas watermark dan keterlambatan transport di atas 5 detik ditolak dan memicu lockout. Penyimpanan candle dan keputusan bersifat append-only.
- M1 memiliki bid dan ask OHLC terpisah. M5, M15 dan H1 hanya tersusun dari partisi M1 yang lengkap, sesuai grid UTC. Bucket startup parsial, interval kosong, kalender unknown dan batas sesi parsial tidak menghasilkan candle. Tidak ada forward fill.
- Kalender menyediakan bukti coverage dengan `known_at` dan closure eksplisit. Interval di luar coverage unknown. Closure terverifikasi tidak dihitung sebagai gap; interval hilang saat sesi open mereset readiness. Lonjakan jam lebih dari enam jam dicatat sebagai satu rentang gap, kecuali kalender telah mengonfirmasi cakupan closure untuk rentang tersebut.

## Operasi

Quote mencapai stale pada usia 30 detik dan pulse koneksi habis pada 45 detik. Reconnect memakai backoff 1, 2, 4 detik dan seterusnya hingga 30 detik. Circuit breaker terbuka setelah dua kegagalan beruntun, menunggu 30 detik, lalu membutuhkan dua quote baru sebagai probe. Kesenjangan data, putus koneksi, dan anomali quote memblokir akun sampai warmup yang relevan siap. Shutdown menangani SIGINT/SIGTERM, menutup adapter dan mencatat STOPPED untuk transport berjalan. API menilai usia snapshot saat request sehingga kegagalan proses writer tercermin setelah batas freshness.
