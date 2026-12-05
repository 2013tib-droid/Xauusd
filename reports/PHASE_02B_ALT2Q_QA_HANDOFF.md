# Phase 02B-ALT2-Q · Handoff

**NO QUALIFIED PROVIDER.** Baseline `620f63a08ea554b792a1bfc385974dab0cccd05c`. Candidate SHA adalah commit pada `codex/phase-02b-alt2-qualification` yang memuat laporan ini dan tertera sebagai `head_sha` pada run qualification. [Actions](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-02b-alt2q.yml)

| Gate | Sepaul | EV |
|---|---|---|
| Monthly dan overall missing ratio ≤0,5% | NOT VERIFIED | NOT VERIFIED |
| Zero unresolved critical structural errors | Snapshot M1 lulus pemeriksaan struktural yang diuji. Target penuh NOT VERIFIED. | NOT VERIFIED |
| Zero unresolved conflicting accepted candles | Nol konflik teramati. Belum ada accepted dataset. | NOT VERIFIED |
| Zero synthetic candles | NOT VERIFIED | NOT VERIFIED |
| Zero lookahead leakage | Regression point-in-time lulus pada fixture. Validasi dataset target NOT VERIFIED. | NOT VERIFIED |
| Verified provenance | NOT VERIFIED | NOT VERIFIED |
| Verified usage rights | NOT VERIFIED | NOT VERIFIED |
| Verified feed-specific historical calendar | NOT VERIFIED | NOT VERIFIED |
| Deterministic rebuild | Diagnostik snapshot dapat direplay. Accepted target NOT VERIFIED. | NOT VERIFIED |

Jan 2020–Nov 2026 tetap menjadi target. Untuk Sepaul, peroleh bukti broker, izin, kalender, cakupan yang kurang dan aturan agregasi menggunakan draf di laporan. Untuk EV, audit dapat dilanjutkan dari pilot yang diperoleh secara sah. [Sepaul](PHASE_02B_ALT2Q_SEPAUL_REPORT.md) · [EV](PHASE_02B_ALT2Q_EV_ACCESS_REPORT.md)

## Reproduksi source-only

```bash
git rev-parse HEAD
git diff --binary 620f63a08ea554b792a1bfc385974dab0cccd05c HEAD
python3.12 -m venv ../alt2q-venv
source ../alt2q-venv/bin/activate
python -m pip install -r requirements-data.txt
bash scripts/test_phase_02b_sq.sh
python -m pytest -q scripts/test_phase_02b_alt2.py
umask 077
python scripts/download_phase_02b_alt2.py ../alt2q-private --only C.zip
python -m scripts.audit_phase_02b_alt2q ../alt2q-private/C.zip ../alt2q-diagnostics
for f in gap_classification.jsonl extreme_returns.json diagnostic_summary.json; do
    cmp "reports/phase_02b_alt2q/$f" "../alt2q-diagnostics/$f" || exit 1
done
(cd reports/phase_02b_alt2q && sha256sum -c SHA256SUMS)
```

Gunakan akses dan hak pakai yang sesuai untuk replay arsip. Source artifact dari Actions memuat snapshot Git, exact binary diff terhadap baseline, dan SHA-256 keduanya. Data mentah dan dataset accepted tidak termasuk.
