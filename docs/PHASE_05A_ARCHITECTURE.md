# Phase 05A Realtime Architecture

Backend XAUUSD satu instrumen dan satu sumber per jurnal. Adapter memasok quote bid/ask dan peristiwa transport ke satu writer. Setiap event melewati validasi, pembentukan candle, gate operasional, dan strategi v1 dalam urutan penerimaan. Satu transaksi SQLite memasukkan event beserta proyeksinya. API Phase 05B membaca snapshot yang sudah committed.

```mermaid
flowchart LR
  A["Mock / rekaman sintetis / kandidat MT5"] --> P["Processor dan gate operasional"]
  P --> C["Candle M1, M5, M15, H1"]
  C --> S["SignalEngine v1 · S01–S05"]
  S --> D["SQLite WAL · event, keputusan, checkpoint"]
  D --> R["FastAPI GET · Phase 05B"]
  D --> J["Replay event dan rekonsiliasi lokal saat restart"]
```

## Penyimpanan dan recovery

- `configs` menyimpan manifest kanonik beserta digest SHA-256. Manifest mengikat engine baseline, parameter strategi, konfigurasi realtime, spesifikasi instrumen, kalender, berita, dan versi semantik jurnal.
- `market_events` menyimpan identitas, fingerprint, payload dan urutan commit. `candles` dan `signals` mempunyai unique key. `health_events` menyimpan perubahan kondisi. `audit_logs` mencatat insiden, keputusan penerimaan yang relevan, serta rentang gap.
- `checkpoint` menyimpan offset event, snapshot status/pasar, dan hasil verifikasi quote pada sinyal aktif. `BEGIN IMMEDIATE`, WAL, `synchronous=FULL`, foreign keys dan pemeriksaan offset melindungi penulisan atomik dan menolak writer yang tertinggal.
- Restart merakit ulang state in-memory dari event yang sudah committed, termasuk bucket terbuka dan warmup. Recovery memeriksa identity, setiap proyeksi, foreign keys, manifest dan checkpoint. Ketidaksesuaian menghentikan writer. Jika sebuah transaksi gagal, rollback membuang semua proyeksi parsial dan replay memulihkan state sebelum retry. Rekonsiliasi ini berada di dalam SQLite lokal.
- Startup recovery memindai seluruh jurnal. Prototipe ini memakai satu writer, satu volume lokal dan satu manifest immutable per database. Buat jurnal baru untuk konfigurasi/sumber baru. Retensi, migrasi skema, replikasi, dan kapasitas beban live belum diverifikasi.
- IQA memakai manifest jurnal v2. Writer menolak jurnal lama karena urutan quote dan keputusan eligibility bisa berbeda saat replay. Buka jurnal lama lewat API untuk membaca arsip historis atau gunakan file baru untuk replay fixture. Signal ID baru mengikat manifest v2. Pertahankan jurnal asli untuk audit.

## Dependensi

Python 3.12 mempertahankan kompatibilitas runner riset. Modul ingest memakai standard library dan engine yang sudah ada. FastAPI dengan Pydantic menyediakan validasi query dan respons beserta kontrak OpenAPI 3.1. Uvicorn menjalankan server ASGI. Pin Phase 05A terpisah dalam `requirements-realtime.txt`. Dependency terminal MT5 hanya dimuat di adapter opsional. SQLite memakai modul `sqlite3` bawaan Python.

## Demo lokal

Jalankan dari root repository pada Python 3.12.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-realtime.txt
demo_dir="$(mktemp -d)"
python -m xauusd.realtime replay --source mock --db "$demo_dir/mock.sqlite3"
python -m xauusd.realtime serve --db "$demo_dir/mock.sqlite3" --port 3000
```

Dari terminal kedua:

```bash
curl -i http://127.0.0.1:3000/health
curl 'http://127.0.0.1:3000/api/v1/market'
curl 'http://127.0.0.1:3000/api/v1/candles?timeframe=H1&limit=2'
curl 'http://127.0.0.1:3000/api/v1/signals/history?timeframe=M5&strategy_id=S01&limit=2'
curl 'http://127.0.0.1:3000/api/v1/signals/latest?timeframe=M15'
curl 'http://127.0.0.1:3000/openapi.json'
```

Demo mereplay jam fixture Maret 2026. Server memakai UTC saat ini, sehingga `/health` melaporkan stale dan `actionable_now` bernilai false. History tetap dapat dibaca. Ganti sumber ke `--source recorded` dan gunakan file SQLite baru untuk demo rekaman singkat. Menjalankan ulang replay dengan konfigurasi dan file yang sama memverifikasi recovery dan mengabaikan duplicate events.

[Spesifikasi market data](PHASE_05A_MARKET_DATA_SPEC.md) · [Spesifikasi sinyal](PHASE_05A_SIGNAL_SERVICE_SPEC.md) · [Kontrak API](PHASE_05A_API_SPEC.md)
