# Phase 03C-IQA — Test report

## Runs

| Checkout dan pengujian | Hasil |
|---|---|
| Baseline `e30c5b8`, suite lengkap termasuk Phase 02B-alt2 | 331 passed |
| Kandidat `a7c1fc92`, suite yang disediakan repository | 346 passed |
| Kandidat `a7c1fc92`, assertion adversarial sebelum patch | 26 failed, 9 passed |
| Revisi `529cbda`, adversarial IQA | 45 passed |
| Revisi `529cbda`, suite lengkap termasuk Phase 02B-alt2 | 391 passed |
| Baseline dan revisi, JS dan Python/JS parity | 48 manual execution, 14 invalid config, 2 annualization, 4 precision boundaries. Parity 9 kasus, 420 trade, 30.000 bar. Golden fixture byte-identik. Static build lulus. |
| Protected-path comparison, dataset commit guard, dependency check | PASS |
| Original CI, exact SHA dan artefak byte-identik | [Run 47011517035](https://github.com/2013tib-droid/Xauusd/actions/runs/47011517035) |
| Revised CI, exact SHA dan artefak byte-identik | [Run 47016516040](https://github.com/2013tib-droid/Xauusd/actions/runs/47016516040) |

Pengujian lokal memakai Python 3.12.14, Node 24.22.3, dan dependency Python sesuai workflow. GitHub Actions memakai Python 3.12 dan Node 22. Suite lengkap memberi 127 warning deprecation pandas yang sama pada baseline, original, dan revisi.

## Cakupan dan oracle

| Area | Assertion yang dijalankan |
|---|---|
| Qualification | Numerical all-pass dengan flag dan lineage palsu. Source kosong, malformed, historis, serta holdout eksplisit. Fold palsu diuji dengan iterator yang menggagalkan tes jika disentuh. |
| Tick dan M1 | Oracle bid/ask signed PnL dan first touch untuk LONG/SHORT. Pada timestamp sama, sequence menentukan STOP atau TARGET, dan event setelah exit tidak menambah MFE/MAE. M1 stop-first, bounds, quote pembuka konflik, non-grid, late dan missing quote. Expiry pada 59.999999, 60 dan 60.000001 detik. Closure dan reopen, coverage yang hilang, gap liquidation, timeout, spread, slippage dan komisi. |
| Prefix dan signal | Replay ulang setiap event boundary dalam stream sintetis terpilih mulai dari sinyal S01 yang dapat dieksekusi hingga dua bar berikutnya, pada tick dan M1. Pembanding memeriksa event, trade, signal dan equity, termasuk prefix dari hasil penuh. SignalEngine standalone dengan equity dan posisi yang diketahui pada waktu itu menghasilkan sinyal yang sama. Smoke suite existing mencakup S01–S05 × M5/M15 × M1/tick. |
| Portfolio | Oracle presisi rasional, cap pertama, pending slot, duplicate ID, stale reservation, out-of-order dan malformed mark, dan latching daily/weekly. Pemeriksaan in-memory terpisah menjalankan denial portfolio sambil membandingkan events, trades, signals, balance standalone dengan replay tanpa portfolio. |
| Metrics | Oracle rational untuk gross/net, expectancy USD/R, PF, closed trade count, dan variance daily. Uji all-win, all-loss, all-flat, empty dan fungsi status PF. MAE/MFE, durasi trade, exposure union, daily dan observed-intraday drawdown. Tes adversarial untuk risiko nol/negatif/NaN, infinity, overflow return, biaya yang tidak seimbang, trade duplikat, timestamp terbalik, counts dan domain threshold. |
| Walk-forward | Delapan fold default diverifikasi satu per satu. Boundary outcome dengan presisi mikrodetik, test outcome tepat fold end, batas warmup, dan pemilihan dari training sebelum test. Mutasi data test tidak mengubah winner bila callback training hanya memakai argumennya. Eksperimen callback state reuse dan kandidat `external` mengonfirmasi limitation integrasi. |
| Statistics | Bootstrap circular non-konstan dengan seed tetap dan oracle indeks independen. DSR dengan skew/kurtosis eksplisit, trial annualized, data degenerate dan unit hilang. CSCV enumerasi enam kombinasi nontrivial plus 70 kombinasi default dalam kasus ranking stabil/ties. Panel tidak sejajar, insufficient observations, dan overflow. |
| Registry | 210 eksperimen per registry. Independently rehash config strategy, research config, dan 420 identitas eksperimen. Sebanyak 42 identitas dataset yang dihasilkan ulang, dengan 5 eksperimen per stream. Seluruh fields eksperimen yang sudah ada cocok. |

## Artefak dan checksum

| File atau hash | Nilai |
|---|---|
| GitHub artifact original [15675581100](https://github.com/2013tib-droid/Xauusd/actions/runs/47011517035/artifacts/15675581100), ZIP | `393d48c652b37407dbbce69591370610b769e12ff371b0c84564f7d247f64cc8` |
| GitHub artifact revisi [15677461266](https://github.com/2013tib-droid/Xauusd/actions/runs/47016516040/artifacts/15677461266), ZIP | `9ef92803c670f50f47fec7f37d519fd537798b6b5ec8f612f865b3bd67512896` |
| Registry original | `119b1b1b686e72881dccaffc950d3263192f6ef6e549093a4bbe40bf13b39f05` |
| Registry revisi | `969d244caf45961f0751d522b36187b310c86d9bb6c3e0eedef2cec288bfc251` |
| Research config | `812fa749088716fe3fed6876b9e410c68342ba2a7465327e727f7e3ed4690566` |
| Approved strategy config | `6779bd7d4fefd41ed345f353bce7e1ab512c00783c73e7515e2435714eac6ad2` |

Checksum ZIP cocok dengan metadata GitHub. Kedua `candidate.sha` cocok dengan head SHA yang dilaporkan GitHub. Pemeriksaan internal `sha256sum -c SHA256SUMS` lulus. Registries lokal cocok byte demi byte dengan kedua ZIP. Registry revisi menghasilkan file identik pada dua eksekusi lokal.

## Reproduksi

Jalankan dari checkout yang relevan dengan dependency workflow. Registry dihasilkan dari checkout SHA yang hendak diverifikasi. Pada branch bukti, gunakan checkout revisi engineering untuk mengulangi generasi registry revisi.

```bash
export PYTHONTZPATH='' PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python scripts/check_dataset_commit.py
python -m pytest -q tests/ scripts/test_phase_02b_alt2.py
node web/tests/parity.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
bash web/build.sh
python -m xauusd.research.phase03c.registry \
  --source-sha "$(git rev-parse HEAD)" --output /tmp/phase-03c-registry.json
```

Jalankan verifier dari root branch bukti.

```bash
(cd reports/phase_03c_iqa && sha256sum -c SHA256SUMS)
python reports/phase_03c_iqa/verify_registries.py \
  reports/phase_03c_iqa/experiment-registry-original.json \
  reports/phase_03c_iqa/experiment-registry-revised.json
```
