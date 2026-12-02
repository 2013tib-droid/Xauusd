# Phase 02B-SQ · Runtime dan regresi

Kandidat `6410c619bb7219bf0172dfec108078dfc139a9c1` diuji pada tree terisolasi dengan Python 3.12.14, dependensi `requirements-data.txt` yang dipin, dan Node 24.22.3. Node 22 ditetapkan pada CI. Report sebelum Phase 02B-SQ (`f3ab7dd`) menambahkan empat berkas Markdown di atas kandidat.

| Pemeriksaan | Hasil lokal |
|---|---|
| Full Python suite | 161 lulus, 127 peringatan deprecation pandas, 3,59 detik. |
| JavaScript regression | 68 lulus, 48 manual execution + 14 konfigurasi invalid + 2 annualization + 4 batas presisi. |
| Engine Python ↔ JavaScript | 9 kasus, 420 trade, 487 fill, 30.000 bar M15 fixture sintetis. Parity runner memeriksa fill per trade. |
| Golden fixture regeneration | Exit 0. `fixture.csv.gz` dan `expected.json` identik byte demi byte. |
| Dataset commit guard | Exit 0 pada tree kandidat. |
| Static Pages build | Exit 0 pada `web/build.sh`. |
| Source qualification | 12 tes terpilih lulus, 26 deselected. Termasuk parsing/timestamp HistData, decode, retry, serta pembeda kegagalan download dan closure. |
| Calendar qualification | 6 tes terpilih lulus, 32 deselected. Termasuk scope calendar, DST ambigu, dan closure pada fixture. Jadwal produksi HistData tidak terverifikasi. |
| Accepted export dan delta QA | 14 tes lulus. Termasuk export negatif, gap aktif di bawah toleransi M1, identitas kalender, export diagnostik terpisah, dan preflight terhadap sidecar yang diubah. |
| Reproduksi source-only | ZIP diekstrak tanpa clone. SHA-256 berkas, pip check, guard, 161 tes Python, JS dan parity, regenerasi golden, dan build Pages lulus pada pohon ekstraksi. |

Jumlah tes suite tetap sama. Pemeriksaan kelompok memakai subset dari suite. Runtime ini dijalankan dalam sesi kualifikasi. Review independen GPT menggunakan paket sumber masih diperlukan. GitHub Actions melaporkan sukses untuk kandidat dan report sebelumnya. Job deploy Pages pada event PR dilewati sesuai workflow. Workflow handoff membangun Pages secara lokal di runner. [CI kandidat](https://github.com/2013tib-droid/Xauusd/actions/runs/46775618574) · [CI report sebelumnya](https://github.com/2013tib-droid/Xauusd/actions/runs/46776804104)

## Output aktual GitHub Actions

Workflow Phase 02B-SQ selesai **success** pada head `070348d90a6a95b41e7ddb0c73093f40e86d43d4`. Runner memakai Python 3.12.16 dan Node v22.23.5. Pemeriksaan Git memastikan package runtime, konfigurasi, tes, fixture, dan dependensi pada head identik dengan kandidat `6410c61`. Workflow `Situs & Uji` juga selesai **success** pada head yang sama. [Log regresi](https://github.com/2013tib-droid/Xauusd/actions/runs/46813420531/job/143229036665) · [Situs & Uji](https://github.com/2013tib-droid/Xauusd/actions/runs/46813420542)

```text
No broken requirements found.
Dataset commit guard PASS
161 passed, 127 warnings in 3.48s
✓ 48 manual execution, 14 invalid config, 2 annualization cases
✓ 4 pass/fail precision boundary cases
✓ paritas JS ↔ Python cocok: 9 kasus, 420 trade, 30000 bar
Verified fixture totals: 9 cases, 420 trades, 487 fills, 30000 bars
Golden fixture regeneration PASS (byte-identical)
Static Pages build PASS
12 passed, 26 deselected in 0.65s
6 passed, 32 deselected in 0.57s
14 passed, 16 warnings in 1.30s
```

Run tersebut juga mengunggah kedua paket. CI menjalankan regresi dan build dengan fixture sintetis. Replay yang memerlukan arsip HistData privat dicatat terpisah di bawah. [Source-only](https://github.com/2013tib-droid/Xauusd/actions/runs/46813420531/artifacts/15572380582) · [Laporan dan log](https://github.com/2013tib-droid/Xauusd/actions/runs/46813420531/artifacts/15572245919)

## Engine compatibility

- Accepted CSV memakai bid OHLC dengan bar-open UTC. Adapter Python memakai zona UTC dan adapter JavaScript offset nol. M5 dan M15 berada di grid UTC.
- H1/H4 dan timeframe lain memakai `available_at_utc` pada akhir bar ditambah latency konfigurasi. Prefix invariance dan lookup point-in-time diuji pada fixture. Flag anomaly retrospektif tetap diagnostik.
- Export accepted memerlukan verdict `ACCEPTED`, resolusi karantina, identitas dataset cocok, dan pemindaian interval candle yang hilang. Gap aktif atau kalender unknown memblokir ekspor. Export diagnostik memakai JSONL dan jalur terpisah.
- Workflow backtesting yang mengambil data historis perlu memanggil `preflight-export` dengan provider, kind, layout, config, range, timeframe dan data root yang sama. Konsumsi hanya pasangan CSV dan sidecar yang diperiksa, dan hentikan peluncuran jika exit nonzero. Pin dataset version dan SHA-256 dalam metadata backtest dan gunakan salinan snapshot hanya-baca untuk mencegah perubahan setelah preflight. Untuk alur impor web, gate perlu ditegakkan oleh pembuat bundle atau launcher sebelum file diberikan ke UI. Engine Phase 02A tetap pada model eksekusi fixed spread. [Runbook](../docs/DATA_PIPELINE_RUNBOOK.md)

## Perintah pemeriksaan terpilih

```bash
python -m pytest -q tests/data_pipeline -k 'histdata or decoder or closure or deadline or download or retry'
python -m pytest -q tests/data_pipeline -k 'calendar or dst_ambiguity'
python -m pytest -q tests/data_pipeline/test_qa_resolution.py
```

## Uji CLI pada sampel aktual November 2026, M15

| Operasi | Exit | Hasil |
|---|---:|---|
| `export` | 1 | Mensyaratkan verdict ACCEPTED. CSV accepted tidak terbentuk. |
| `preflight-export` | 2 | Gagal karena sidecar accepted tidak tersedia. |
| `export-diagnostic` | 0 | 920 bar pada JSONL diagnostik privat dengan metadata `engine_compatible=false`. |

Source-only QA, uji CLI, dan audit M1 menggunakan kandidat asli. Script Phase 02B-SQ berada di luar package runtime produksi.

## Replay lima pilot lama

Dua clean rebuild menggunakan lima ZIP yang diperoleh lagi dari form HistData. Kelima raw SHA-256 cocok dengan manifest sebelumnya. Baseline `370fb58` dan kandidat `6410c61` selesai exit 0 dari data root terpisah.

| Pilot | File Parquet diperiksa per rebuild | Verdict |
|---|---:|---|
| 2020-volatility | 42 | NOT VERIFIED |
| 2022-holiday | 35 | NOT VERIFIED |
| 2024-dst | 42 | NOT VERIFIED |
| 2026-dst-m1 | 42 | NOT VERIFIED |
| 2026-dst-tick | 42 | NOT VERIFIED |
| **Total** | **203** | |

Seluruh 203 checksum fisik baseline cocok dengan manifest lama. Pada perbandingan silang, 29 normalized dan 29 validated cocok secara fisik. Sebanyak 145 processed menghasilkan file fisik berbeda karena kolom `dataset_version` berubah. Seluruh isi processed yang lain cocok baris demi baris setelah memeriksa identitas versi masing-masing. Checksum logis dan fisik diperiksa pada kedua rebuild, dan cakupan acceptance tetap NOT VERIFIED. [Manifest QA](PHASE_02B_HISTDATA_DATASET_MANIFESTS.json) · [Panduan paket](PHASE_02B_SQ_QA_HANDOFF.md)

Tick Desember 2022 juga direplay penuh melalui pipeline kandidat. Kandidat memproses 3.391.139 quote dan memeriksa 176 Parquet, terdiri atas 26 normalized, 25 validated dan 125 processed. Hasil perbandingan OHLC, jumlah record, menit teramati, distribusi spread dan frekuensi tick cocok dengan pemindaian kolumnar untuk bulan itu. Accepted export M5/M15 tetap diblokir. Tiga bulan tick utama serta sampel freshness diukur menggunakan pemindaian kolumnar. Replay kandidat kanonik mencakup Desember 2022 penuh dan jendela Maret 2026 dari pilot lama. [Audit bulanan](PHASE_02B_HISTDATA_MONTHLY_COVERAGE.json)
