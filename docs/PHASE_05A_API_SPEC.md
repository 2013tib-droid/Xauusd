# Phase 05A API Specification

Versi endpoint `/api/v1` dengan metadata OpenAPI versi 1.1.0. Kontrak OpenAPI 3.1 tersedia di `GET /openapi.json`. Server default bind ke loopback. Enam route aplikasi menerima GET dan membaca SQLite dalam transaksi read-only per request.

| Route | Respons |
| --- | --- |
| `GET /health` | 200 saat gate sumber sehat; 503 saat feed, kalender, news, circuit, clock atau storage bermasalah. |
| `GET /api/v1/market` | Identitas dan spesifikasi instrumen, quote terakhir, usia data, `usable`. Quote dapat null sebelum tersedia. |
| `GET /api/v1/candles` | Candle closed M1/M5/M15/H1 dengan bid/ask OHLC dan waktu availability. |
| `GET /api/v1/signals/latest` | Keputusan latest untuk setiap pasangan timeframe–strategi, termasuk `actionable_now`. |
| `GET /api/v1/signals/history` | Keputusan immutable dengan field yang tersimpan saat publish. |
| `GET /api/v1/system/status` | Connection, heartbeat, circuit, kalender, news, batas freshness, generation, checkpoint dan readiness per akun. |

`limit` berjangkauan 1–200, default 50. `after` dan `snapshot_id` adalah cursor integer per endpoint dan per jurnal. Gunakan `next_after` dan `snapshot_id` dari respons sebelumnya dengan filter yang sama. `next_after=null` berarti akhir hasil. Data diurutkan menaik menurut urutan commit. Filter `timeframe` menerima M1/M5/M15/H1 di candles dan M5/M15 di signals. Filter `strategy_id` menerima S01–S05 di signals. Nilai filter dan cursor yang tidak sah, parameter tak dikenal, dan parameter berulang pada route koleksi menghasilkan 422. Storage yang hilang, korupsi checkpoint yang terdeteksi, dan payload respons yang gagal validasi menghasilkan 503.

Payload sukses keenam route aplikasi membawa `experimental_status=EXPERIMENTAL`. `/health` menunjukkan kondisi feed dan gate global. Gunakan readiness per akun untuk warmup M5/M15.

Pada latest, `direction`, `entry_reference`, `sl`, `tp`, dan `reason_codes` adalah rekaman saat publikasi. `actionable_now` mengevaluasi baris terbaru pada pasangan strategi–timeframe, generation aktif, warmup, freshness, waktu request sebelum expiry, dan validasi quote terhadap bracket publikasi. `eligibility_reason` menjelaskan penolakan dan bernilai null ketika eligible. `validated_entry_price` memuat ask untuk BUY atau bid untuk SELL ketika eligible dan null pada kondisi lain. History hanya menyediakan field publikasi.

Kode eligibility mencakup `NO_DIRECTIONAL_SIGNAL`, `SUPERSEDED`, `GENERATION_CHANGED`, `EXPIRED`, `OBSERVATION_CLOCK_BEHIND`, `DATA_UNAVAILABLE`, `ELIGIBILITY_UNAVAILABLE`, `ENTRY_QUOTE_UNAVAILABLE`, `SPREAD_ATR_LIMIT`, `STOP_ALREADY_REACHED`, `TARGET_ALREADY_REACHED`, `ENTRY_RISK_BUDGET_EXCEEDED`, dan `ENTRY_PRICE_CHANGED`. Satu respons membaca quote, checkpoint, dan proyeksi dari satu transaksi. Pada halaman lanjutan, `snapshot_id` menahan keanggotaan baris sementara eligibility memakai checkpoint dan waktu saat request tersebut. Jurnal lama menyediakan arsip history dengan eligibility dinonaktifkan.

[Contoh respons API dari fixture](../examples/phase_05a/api-responses.v1.json) · [Instruksi demo](PHASE_05A_ARCHITECTURE.md#demo-lokal)
