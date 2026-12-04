# Phase 02B-SQ · Handoff untuk Independent GPT QA

| Referensi | Nilai |
|---|---|
| Baseline kode lama | `46444ee36e05b630dedeea3fc158b972adfa3fe9` |
| Baseline reproduksi dengan manifest pilot | `370fb58caba9cf6f01c60d85545bca2813fe4749` |
| Branch | `codex/phase-02b-historical-data` |
| Base PR `main` | `d12e5e8bf9efb8ba19cb4dfa8991473a31000eae` |
| Candidate SHA | `6410c619bb7219bf0172dfec108078dfc139a9c1` |
| Report SHA sebelum Phase 02B-SQ | `f3ab7dda83813b49e522b9505e2676b67d874b09` |
| Qualification report revision | Commit yang memuat berkas ini. Artifact laporan mencatat hash-nya di `REPORT_COMMIT_SHA.txt`. |
| PR | [#7 · draft dan open saat diperiksa](https://github.com/2013tib-droid/Xauusd/pull/7) |
| GitHub Actions | [Run bukti 46813420531](https://github.com/2013tib-droid/Xauusd/actions/runs/46813420531) · [Checks head PR](https://github.com/2013tib-droid/Xauusd/pull/7/checks) |
| Paket | `XAUUSD-02B-SQ-source-only-6410c61` dan `XAUUSD-02B-SQ-reports` pada run GitHub Actions. Keduanya memuat `SHA256SUMS`. Artifact laporan juga memuat output regresi untuk commit yang dikemas. |

**HistData technical suitability NOT QUALIFIED · rights UNRESOLVED · kalender NOT VERIFIED · coverage NOT VERIFIED · cross-provider NOT VERIFIED · pipeline REVISION REQUIRED · acceptance NOT VERIFIED · full backfill HOLD.** [Verdict lengkap](PHASE_02B_HISTDATA_QUALIFICATION_REPORT.md)

161 tes Python, 68 regresi JavaScript, 9 parity cases, 420 trades dan 487 fills lulus. Fixture reproducibility, dataset guard, Pages build, negatif accepted export dan tes scope kalender lulus. Lima pilot lama berhasil direbuild pada baseline dan kandidat. Keduanya memverifikasi 203 Parquet. Status Independent Qualification QA menunggu review GPT. Full backfill dan merge tetap HOLD. [Laporan tes](PHASE_02B_SQ_TEST_REPORT.md)

## Blocker untuk reviewer

1. Telusuri 749 konflik OHLC yang ditemukan pada arsip M1 November 2026 dan minta publikasi sampai cutoff. Data yang tersedia pada kedua format berhenti 13 November.
2. Periksa duplikat 2021 dan predikat konflik validator, yang membandingkan quality flags bersama payload. Pisahkan penyebab data tidak terurut dari diskrepansi harga dengan tes regresi yang mempertahankan karantina dan zero-conflict gate. Untuk kasus lintas tahap, reproduksi 5 November 2026 23:59 UTC. Satu record ditahan saat normalisasi dan pasangan konflik masih muncul di layer validated. Accepted export tetap terblokir.
3. Dapatkan hak penggunaan dan kalender historis yang terikat feed. Coverage tetap `null` sampai denominator aktif dapat dihitung.
4. Dapatkan quote independen via kanal resmi. Pakai Dukascopy sebagai pembanding dan XM/MT5 hanya sebagai referensi eksekusi broker. Bukti per-provider dan paket reproduksi memungkinkan QA dilanjutkan tanpa menggabungkan series.

## Reproduksi tanpa git clone

Ekstrak artifact source-only ke direktori baru. `REPRODUCE.md` dan [panduan di repository](../docs/PHASE_02B_SQ_REPRODUCE.md) memberikan urutan lengkap dan detail replay asli. Python 3.12, Node 22/24, Bash, Git lokal, serta dependensi Python dari registry atau cache dibutuhkan.

```bash
sha256sum --check SHA256SUMS
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r candidate/requirements-data.txt
python -m pip check
cd candidate
git init -q
git add -- .
python scripts/check_dataset_commit.py
python -m pytest -q tests/
node web/tests/engine_regression.mjs
node web/tests/parity.mjs
sha256sum web/tests/fixture.csv.gz web/tests/expected.json > ../golden.before.sha256
python web/tests/make_fixture.py
sha256sum --check ../golden.before.sha256
bash web/build.sh
```

Replay historis memerlukan lima ZIP privat yang cocok dengan manifest raw. Paket memuat source baseline dan candidate serta metadata/hashes. Jalankan dari root paket dengan virtualenv aktif.

```bash
QA_ZIPS=/absolute/path/to/private-histdata-zips
QA_REPLAY=$(mktemp -d)
(cd replay-baseline && python -m scripts.replay_historical_pilot \
    --data-root "$QA_REPLAY/baseline" --raw-directory "$QA_ZIPS")
(cd candidate && python -m scripts.replay_historical_pilot \
    --data-root "$QA_REPLAY/candidate" --raw-directory "$QA_ZIPS" \
    --baseline-root "$QA_REPLAY/baseline")
```

Untuk mengulang audit bulanan, impor ZIP yang cocok dengan inventory pada `--data-root` privat dengan operasi `ingest --offline --input --partition --expected-sha256`. Gunakan layout yearly untuk M1 2020–2025 dan monthly untuk M1 2026 serta tick. Impor partisi bulan lokal sebelumnya bila tercantum untuk jendela UTC. Jalankan dari workspace yang memuat script Phase 02B-SQ.

```bash
set -e
for month in 2020-03 2021-11 2022-12 2023-03 2024-11 2025-03 2026-03 2026-11; do
  python -m scripts.qualify_histdata_pilots --data-root "$PRIVATE_DATA" \
      --output "$QA_EVIDENCE" --kind m1 --month "$month"
done
for month in 2020-03 2022-12 2026-03 2026-11; do
  python -m scripts.qualify_histdata_tick_scan --data-root "$PRIVATE_DATA" \
      --output "$QA_EVIDENCE" --month "$month"
done
python -m scripts.qualify_histdata_pilots --data-root "$PRIVATE_DATA" \
    --output "$QA_EVIDENCE" --kind tick --month 2022-12 --compare
```

## Exact changed files

Untuk daftar lengkap delta PR sebelum Phase 02B-SQ, gunakan `git diff --name-status d12e5e8 f3ab7dd` pada checkout lokal.

Daftar berikut mencatat perubahan kandidat sejak snapshot pilot awal `370fb58`.

```text
.gitignore
docs/DATA_PIPELINE_RUNBOOK.md
scripts/replay_historical_pilot.py
tests/data_pipeline/test_pipeline.py
tests/data_pipeline/test_qa_resolution.py
xauusd/data_pipeline/calendar.py
xauusd/data_pipeline/cli.py
xauusd/data_pipeline/export.py
xauusd/data_pipeline/ingest.py
```

Empat laporan lama ditambahkan setelah kandidat.

```text
reports/PHASE_02B_DELTA_TEST_REPORT.md
reports/PHASE_02B_QA_RESOLUTION_REPORT.md
reports/PHASE_02B_REPLAY_VERIFICATION_REPORT.md
reports/PHASE_02B_SOURCE_REQUALIFICATION_REPORT.md
```

Daftar berikut mencatat perubahan Phase 02B-SQ sejak report SHA.

```text
reports/PHASE_02B_HISTDATA_CALENDAR_REPORT.md
reports/PHASE_02B_HISTDATA_CONSISTENCY.json
reports/PHASE_02B_HISTDATA_CONSISTENCY_REPORT.md
reports/PHASE_02B_HISTDATA_COVERAGE_REPORT.md
reports/PHASE_02B_HISTDATA_DATASET_MANIFESTS.json
reports/PHASE_02B_HISTDATA_GAP_ANALYSIS.json
reports/PHASE_02B_HISTDATA_INVENTORY.json
reports/PHASE_02B_HISTDATA_LICENSE_REPORT.md
reports/PHASE_02B_HISTDATA_MONTHLY_COVERAGE.json
reports/PHASE_02B_HISTDATA_QUALIFICATION_REPORT.md
reports/PHASE_02B_HISTDATA_SOURCE_EVIDENCE.json
reports/PHASE_02B_HISTDATA_STORAGE_ESTIMATE.md
reports/PHASE_02B_SQ_QA_HANDOFF.md
reports/PHASE_02B_SQ_TEST_REPORT.md
scripts/qualify_histdata_pilots.py
scripts/qualify_histdata_tick_scan.py
```

Berkas untuk handoff GitHub Actions.

```text
.github/workflows/phase-02b-sq.yml
docs/PHASE_02B_SQ_REPRODUCE.md
scripts/package_phase_02b_sq.sh
scripts/test_phase_02b_sq.sh
```
