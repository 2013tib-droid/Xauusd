# Phase 02B · Handoff untuk GPT Independent Data Quality QA

| Identitas | Nilai |
|---|---|
| Baseline main | `d12e5e8bf9efb8ba19cb4dfa8991473a31000eae` |
| Approved engine Phase 02A | `355673b9dcbcc536d1f6853faa1a42bc56bd0f4b` |
| Candidate SHA kode dan tes | `46444ee36e05b630dedeea3fc158b972adfa3fe9` |
| Branch | `codex/phase-02b-historical-data` |
| Draft PR | [#7](https://github.com/2013tib-droid/Xauusd/pull/7) |
| GitHub Actions kandidat kode | [Run 46692996445](https://github.com/2013tib-droid/Xauusd/actions/runs/46692996445) |
| Proposed pipeline verdict | **PASS WITH LIMITATIONS** |
| Historical dataset acceptance | **NOT VERIFIED** |

Commit laporan ditambahkan setelah SHA kandidat, sehingga reviewer dapat
mereplay kode yang dicatat tanpa perubahan terhadap candidate engine.
Diff terhadap engine Phase 02A kosong. Daftar perubahan meliputi
`xauusd/data_pipeline/` (CLI, provider, storage, validation, aggregation,
export, quality), `configs/historical_data.yaml`, `requirements-data.txt`,
`tests/data_pipeline/test_pipeline.py`, kedua script guard/replay,
empat dokumen di `docs/`, laporan Phase 02B di `reports/`, `.gitignore`
dan workflow Pages existing. Daftar eksak dari final head:

```sh
git diff --name-status d12e5e8bf9efb8ba19cb4dfa8991473a31000eae...HEAD
git diff --exit-code d12e5e8bf9efb8ba19cb4dfa8991473a31000eae HEAD -- xauusd ':!xauusd/data_pipeline' web/js web/tests
python -m pip install -r requirements-data.txt
python -m pytest tests/ -q
node web/tests/engine_regression.mjs
node web/tests/parity.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
python scripts/check_dataset_commit.py
bash web/build.sh
python -m scripts.replay_historical_pilot --data-root /tmp/xau-independent-qa --retrieve
```

Output lokal aktual untuk kandidat:

```text
147 passed, 111 warnings in 4.79s
✓ 48 manual execution, 14 invalid config, 2 annualization cases
✓ 4 pass/fail precision boundary cases
✓ paritas JS ↔ Python cocok: 9 kasus, 420 trade, 30000 bar
fixture.csv  : 30000 bar M15
expected.json: 9 kasus, 420 trade
```

Golden fixture berisi 487 fill. Lihat [laporan tes](PHASE_02B_TEST_REPORT.md).

## Evidence dan pemeriksaan yang masih terbuka

- [Raw sample manifest](PHASE_02B_PILOT_MANIFEST.json) memuat URL, status,
  ukuran, record count, first/last dan SHA-256.
- [Dataset manifests](PHASE_02B_PILOT_DATASET_MANIFESTS.json) memuat versi,
  inventory hash, processed file checksums, logical hashes, dan upstream identity.
- [Kualifikasi](PHASE_02B_SOURCE_QUALIFICATION_REPORT.md), [rekonsiliasi replay](PHASE_02B_REPRODUCIBILITY_REPORT.md),
  [kualitas](PHASE_02B_DATA_QUALITY_REPORT.json) dan [coverage](PHASE_02B_COVERAGE_REPORT.csv)
  menetapkan lingkup evidence asli.
- Dukascopy HTTP 503 dan widget unavailable. Sampel primer, skala XAUUSD
  aktual, earliest/latest, cross-provider convergence dan full ingestion
  belum diverifikasi. MT5/XM belum terhubung, OANDA practice memberi 401.
  HistData tetap pembanding. [Batasan](PHASE_02B_KNOWN_LIMITATIONS.md).
- Kalender unknown pada pilot membuat batas missing 0,5% dan accepted
  compatibility export real-data belum dapat dibuktikan. Paritas untuk
  fixture M5/M15 tercatat di [laporan kompatibilitas](PHASE_02B_ENGINE_COMPATIBILITY_REPORT.md).

Reviewer berikutnya dapat memeriksa secara independen cutoff dan publication
latency, conflict handling, rumus median spread, bentuk snapshot kalender,
jumlah raw/normalized/validated, dan kontrol hak akses sumber. Ulangi replay
di storage terpisah dan cocokkan seluruh logical hashes. Review sumber primer
harus menuntaskan skala dan jadwal sebelum mengizinkan full ingestion.
