# Phase 05A API Specification

Versi endpoint `/api/v1`. Kontrak machine-readable OpenAPI 3.1 tersedia di `GET /openapi.json`. Server default bind ke loopback. Enam route aplikasi menerima GET dan membaca SQLite dalam transaksi read-only per request.

| Route | Respons |
| --- | --- |
| `GET /health` | 200 saat gate sumber sehat; 503 saat feed, kalender, news, circuit, clock atau storage bermasalah. |
| `GET /api/v1/market` | Identitas dan spesifikasi instrumen, quote terakhir, usia data, `usable`. Quote dapat null sebelum tersedia. |
| `GET /api/v1/candles` | Candle closed M1/M5/M15/H1 dengan bid/ask OHLC dan waktu availability. |
| `GET /api/v1/signals/latest` | Keputusan latest untuk setiap pasangan timeframe–strategi, termasuk `actionable_now`. |
| `GET /api/v1/signals/history` | Keputusan immutable dengan field yang tersimpan saat publish. |
| `GET /api/v1/system/status` | Connection, heartbeat, circuit, kalender, news, batas freshness, generation, checkpoint dan readiness per akun. |

`limit` berjangkauan 1–200, default 50. `after` dan `snapshot_id` adalah cursor integer per endpoint. Gunakan `next_after` dan `snapshot_id` dari respons sebelumnya dengan filter yang sama. `next_after=null` berarti akhir hasil. Data diurutkan menaik menurut urutan commit. Filter `timeframe` menerima M1/M5/M15/H1 di candles dan M5/M15 di signals. Filter `strategy_id` menerima S01–S05 di signals. Nilai filter dan cursor yang tidak sah menghasilkan 422. Storage tidak tersedia menghasilkan 503.

Semua payload sukses membawa `experimental_status=EXPERIMENTAL`. `actionable_now` tambahan pada latest memerlukan baris terbaru pada series yang sama, generation yang masih aktif, quote dan heartbeat fresh, warmup siap, serta waktu request sebelum expiry. Status tersebut berlaku sebagai keputusan eksperimen. `/health` menunjukkan kondisi feed dan gate global. Pembaca menggunakan field readiness per akun untuk menilai warmup M5/M15.

[Contoh respons API dari fixture](../examples/phase_05a/api-responses.v1.json) · [Instruksi demo](PHASE_05A_ARCHITECTURE.md#demo-lokal)
