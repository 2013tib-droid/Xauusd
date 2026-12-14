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

## Execution contract v2 · dashboard sintetis

Pilih kontrak saat membangun jurnal dan menjalankan API loopback.

```sh
python -m xauusd.realtime replay --execution-contract v2 --source mock --db /tmp/phase05a-v2.db
python -m xauusd.realtime serve --execution-contract v2 --db /tmp/phase05a-v2.db
```

V2 menggunakan `GET /api/v2/system/status`, `/api/v2/market`, `/api/v2/candles`, `/api/v2/signals/history`, `/api/v2/signals/latest` dan `/health`. Kontrak OpenAPI berada di `/openapi.json`. Response data memuat `execution_contract_version` dan `config_hash`, termasuk page kosong. Signal memuat `experiment_id` dan `signal_id`. Pembaca menggunakan database, route dan cursor yang sesuai dengan versi kontrak. Format error memakai status HTTP standar dan `detail`. Health mengembalikan 503 ketika jurnal tidak tersedia atau checkpoint tidak memenuhi gate kesehatan. Saat jurnal tidak tersedia, `config_hash` pada respons health bernilai `null`.

| Field | Route dan semantik |
| --- | --- |
| `published_direction` | History dan latest. BUY, SELL atau NO_TRADE dari setup. Field dan timestamp publikasi bersifat immutable. |
| `publication_delay_us` | History dan latest. Selisih candle available dan candle closed dalam mikrodetik. |
| `publication_event_order`, `entry_deadline`, `expires_at` | History dan latest. Ordinal jurnal dan timestamp batas eksklusif untuk keputusan. |
| `publication_invalidation_reason` | History dan latest. Alasan penolakan gate yang diketahui saat publikasi, atau `null`. |
| `current_eligibility` | Latest. `NO_SIGNAL`, `PENDING`, `ELIGIBLE`, `INVALIDATED` atau `EXPIRED`. |
| `candidate_entry_plan` | Latest. Reference, SL, TP, jarak stop, equity, anggaran, planned loss dan lot dari validasi pertama, atau `null`. Plan yang tersimpan dapat tetap tersedia ketika eligibility berakhir. |
| `validated_executable_reference` | Latest. Harga sisi eksekusi, market timestamp, received timestamp, event order dan transport delay dalam mikrodetik dari quote pertama. Hanya tersedia selama `ELIGIBLE`. |
| `remaining_entry_window_us` | Latest. Sisa window menurut jam API dengan batas gate kalender/news dan expiry. Nilai 0 saat signal di luar state pending atau eligible. |
| `invalidation_reason` | Latest. Kode invalidasi atau expiry, atau `null` untuk signal pending, eligible dan NO_SIGNAL. |

Pagination history mengikuti `limit`, `after` dan `snapshot_id`. Endpoint sinyal juga menerima `timeframe` dan `strategy_id`. Latest memakai snapshot untuk memilih row sambil memeriksa validitas terhadap checkpoint dan waktu sekarang. Latest untuk snapshot lama dapat menampilkan `SUPERSEDED`. Tidak ada API tulis. Semua sinyal bertanda **EXPERIMENTAL / NOT_QUALIFIED**. Status sistem menyatakan `dashboard_scope=SYNTHETIC_ONLY`, `live_broker_signal_readiness=BLOCKED` dan `live_broker_connectivity=NOT_VERIFIED`.

[Spesifikasi eksekusi v2](PHASE_05A_LATENCY_V2_SPEC.md)
