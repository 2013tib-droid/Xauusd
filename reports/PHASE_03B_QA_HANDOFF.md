# Phase 03B — QA handoff

Branch kandidat `codex/phase-03b-strategy-framework` dibangun langsung dari baseline IQA `41931c4adb58baa4f4113821d7865f4b6c14b573`. Audit ref sebelum branch menemukan `main` pada `d12e5e8bf9efb8ba19cb4dfa8991473a31000eae` dan Phase 02B ALT2-Q pada `36eb0d48bc1be9531a24475f4443a76b638bd055`, satu commit audit EV R2 setelah baseline. Tip Phase 02B lainnya menggunakan branch terpisah. Delta EV R2 berada di lini kualifikasi. Pemeriksaan workflow Phase 03B membandingkan file engine, web dan gate terkait dengan baseline IQA.

Periksa `head_sha` pada run GitHub Actions dan cocokkan dengan `candidate.sha` serta `source_sha` pada `experiment-registry.json` dari run yang sama. Checkout SHA tersebut sebelum reproduksi. [GitHub Actions Phase 03B](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-03b.yml?query=branch%3Acodex%2Fphase-03b-strategy-framework)

```bash
python -m pip install -r requirements-data.txt jsonschema==4.26.0
export PYTHONTZPATH=''
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python scripts/check_dataset_commit.py
python -m pytest -q tests/ scripts/test_phase_02b_alt2.py
node web/tests/parity.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
bash web/build.sh
python -m xauusd.research.synthetic --source-sha "$(git rev-parse HEAD)" \
  --output /tmp/phase-03b-experiment-registry.json
```

Bandingkan hash input, konfigurasi dan trace pada 70 baris registry. Keluaran schema merepresentasikan rencana pada close. Periksa event `ENTRY` untuk bracket yang dihitung ulang dari harga eksekusi, dan `observed_at` pada exit intrabar untuk waktu ketersediaan OHLC. Engine Phase 03B menerima M5 atau M15 pada akun independen dan mensyaratkan kuotasi open teramati. Bila feed hilang atau terlambat, periksa reason code dan status akhir posisi/pesanan pada registry.

Dokumen rujukan adalah [spesifikasi penelitian](../docs/PHASE_03A_RESEARCH_SPEC.md), [spesifikasi strategi](../docs/PHASE_03B_STRATEGY_SPEC.md), [arsitektur](../docs/PHASE_03B_ARCHITECTURE.md), dan [laporan pengujian](PHASE_03B_TEST_REPORT.md).

- STRATEGY FRAMEWORK ENGINEERING: PASS pada regresi dan fixture sintetis lokal.
- HISTORICAL STRATEGY VALIDATION: BLOCKED.
- PROFITABILITY: NOT VERIFIED.
