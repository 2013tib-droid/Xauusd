# Runbook data historis XAUUSD

Python 3.12, Node.js 22 atau lebih baru untuk tes paritas, dan penyimpanan
privat lokal. Instal dependensi pin untuk pipeline dan regresi engine.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-data.txt
python -m xauusd.data_pipeline --help
```

## Pilot dan replay lokal

Untuk mereplay bukti asli, lihat panduan unduh pada [laporan sumber](../reports/PHASE_02B_SOURCE_QUALIFICATION_REPORT.md)
dan gunakan script `scripts/replay_historical_pilot.py`. Untuk membandingkan
revisi dengan bukti lama, gunakan dua root sesuai
[laporan replay QA](../reports/PHASE_02B_REPLAY_VERIFICATION_REPORT.md). Untuk inspeksi
satu rentang secara manual:

```bash
common=(--provider histdata --kind tick --layout monthly --instrument XAUUSD
        --start 2026-03-08T00:00:00Z --end 2026-03-15T00:00:00Z
        --data-root /tmp/xauusd-private --config configs/historical_data.yaml)
python -m xauusd.data_pipeline qualify "${common[@]}" --dry-run
python -m xauusd.data_pipeline qualify "${common[@]}" --resume --maximum-workers 1
python -m xauusd.data_pipeline normalize "${common[@]}" --offline
python -m xauusd.data_pipeline validate "${common[@]}" --offline
python -m xauusd.data_pipeline aggregate "${common[@]}" --offline
python -m xauusd.data_pipeline verify "${common[@]}" --offline
python -m xauusd.data_pipeline report "${common[@]}" --offline
```

Exit 0 menunjukkan operasi selesai, 1 menunjukkan validation failure atau
report sebelum acceptance, dan 2 menunjukkan operational failure. Report
tetap ditulis ketika verdict belum ACCEPTED. Normalisasi dan validasi dapat
menyimpan hasil serta karantina walaupun exit 1. Gunakan manifest untuk
merekonsiliasi record. Sertakan `--resume` untuk retry kegagalan. Transfer yang
terputus diulang per partisi dari awal. File berhasil diverifikasi checksum
dan dipakai kembali. Retry-After menunda resume HTTP. Rate limit adalah
per proses, sehingga operator harus menjumlahkan throughput bila menjalankan
beberapa proses. Lampirkan expected SHA-256 jika terdapat checksum referensi.

```bash
python -m xauusd.data_pipeline ingest "${common[@]}" --offline \
  --input /path/private/HISTDATA_COM_ASCII_XAUUSD_T202603.zip \
  --partition 2026-03 --expected-sha256 d3b8e84a1573243ed76411a49bbd88671523b08707f832bb1ec0df0ca1fda669
```

HistData menggunakan partisi bulan untuk tick dan bulan atau tahun untuk M1.
Partisi berdasarkan fixed EST, sehingga bagian awal periode UTC dapat
membutuhkan arsip sebelumnya. Mode yearly dan monthly adalah dataset terpisah.
Untuk BI5 lokal, pilih hourly dengan partisi `YYYY-MM-DDTHH` atau daily
`YYYY-MM-DD`. Konfirmasi time basis dan scaling di konfigurasi sebelum
normalisasi. Import MT5 butuh `feed_id` unik broker/server, `timezone`, dan
`timestamp_evidence` di konfigurasi. Input broker harus berupa snapshot CSV
dengan `timestamp` ISO atau `time_msc` epoch ms terverifikasi, `bid,ask` untuk
tick atau `open,high,low,close` untuk M1. Simpan file ekspor dan metadata
broker asli di penyimpanan privat. Input yang clock-nya ambigu dikarantina.

## Kalender dan coverage

Untuk periode terverifikasi, tambahkan interval UTC non-overlap dengan
`provider`, `instrument`, `start`, `end`, `kind` dan `evidence`. Entri MT5
juga wajib memiliki `feed_id` yang cocok persis dengan identitas broker/server
pada konfigurasi sumber. Jadwal provider, instrumen, broker, atau server lain
diabaikan. Entri yang berlaku tanpa identitas eksplisit ditolak. Pakai
`active`, `dst_transition`, `unexpected_outage`, `weekend_closure`,
`daily_maintenance`, `public_holiday`, atau `early_close`. Ganti
`calendar_version` saat jadwal berubah. Interval di luar bukti tercatat sebagai
unknown. Jika sumber memakai jam broker, konversi berdasarkan IANA timezone
dan tzdata pin. Jam ambigu dan jam yang hilang akibat DST memerlukan bukti
offset dari provider. Perbarui konfigurasi hanya untuk periode yang didukung bukti.

Coverage dinilai per bulan dengan batas missing M1 0,5% dari expected verified
active minutes. Log gap minimal 5 menit berisi indikasi missing partisi,
outage terkonfirmasi, atau jadwal status unknown. Statistik robust memakai
median/MAD harian UTC serta absolute floor konfigurasi. Return adalah pecahan,
spread/range/divergence USD per oz, frequency jumlah tick dan stale dalam menit.
Statistik ini retrospektif. Untuk perbandingan, tambahkan
`--reference-manifest PATH` dari provider berbeda di data root yang sama.
DuckDB membandingkan bid close M1 pada opening time yang sama. Matched ratio
menggunakan irisan dibagi gabungan. Return dihitung dari consecutive matched
minutes. Distribusi spread menggunakan spread close M1. Ringkasan status full
coverage perlu periode yang terverifikasi, termasuk jadwal historis lengkap.

## Ekspor engine

```bash
python -m xauusd.data_pipeline export "${common[@]}" --offline --timeframe 5
python -m xauusd.data_pipeline preflight-export "${common[@]}" --offline --timeframe 5
```

Gunakan `--timeframe 15` untuk M15. CSV memakai bid OHLC, UTC bar opening time
dan quote count atau volume kosong jika tidak tersedia. Pilih `source_tz=UTC`
di Python atau offset 0 di JS. Ekspor accepted mensyaratkan verdict dataset
`ACCEPTED` dan hanya memuat bar lengkap yang tersedia saat cutoff. Gap
di rentang bar yang tersedia harus seluruhnya berupa closure kalender
untuk feed tersebut. Boundary yang terpotong oleh request atau publication
latency dicatat sebagai `cutoff_edge`. Gap aktif atau kalender yang belum
terverifikasi memblokir ekspor accepted, termasuk ketika dataset berada
di bawah toleransi missing M1.

Jalankan `preflight-export` sebelum backtest CSV pipeline. Pemeriksaan
mencakup checksum, identitas rilis, verdict, jumlah dan urutan bar, alignment,
serta kecocokan gap dengan kalender dan sidecar. Loader generik Phase 02A
tetap dapat menerima CSV langsung. CSV lama yang dihasilkan sebelum gate
ini perlu dibangun kembali melalui pipeline revisi. Eksekusi Phase 02A
memakai spread tetap.

Untuk inspeksi dataset yang belum diterima, jalankan
`export-diagnostic` sebagai operasi eksplisit. Output berada di bawah
`diagnostics/` sebagai `M5.diagnostic.jsonl` beserta metadata diagnostic
yang membawa verdict. Setiap bar tersedia membawa field kualitas kanonis.
Format JSONL digunakan untuk inspeksi dan berbeda dari format CSV engine.

## Pemeriksaan penyimpanan

```python
import duckdb
duckdb.read_parquet("/path/private/processed/**/15.parquet",
                    hive_partitioning=False).show()
```

`verify` membaca ulang checksum SHA-256 raw dan fisik Parquet, hash baris
logis, serta checksum dan jumlah baris CSV ketika export tersedia. Replay
independen memakai data root kedua. File raw identik dengan sumber dan
tidak ikut Git. Git hanya memuat metadata evidence dan fixtures tes yang legal.
Full ingestion dijalankan manual setelah kualifikasi primer dan kapasitas
storage telah diverifikasi.
