# Phase 02B · Hasil pengujian

Kandidat `46444ee36e05b630dedeea3fc158b972adfa3fe9`. Lokal memakai
Python 3.12.14, Node v24.22.3 dan dependensi dalam requirements-data.txt.

| Pemeriksaan | Baseline | Kandidat |
|---|---:|---:|
| Python suite | 123 lulus, 111 warning | 147 lulus, 111 warning |
| Pipeline Python | — | 24 lulus |
| Regresi JS | 68 lulus | 68 lulus |
| Paritas engine | 9 kasus, 420 trade, 487 fill | 9 kasus, 420 trade, 487 fill |
| Regenerasi fixture dan diff | Lulus | Lulus |
| Build statis Pages | Lulus | Lulus |
| Dataset commit guard | — | Lulus |

```text
123 passed, 111 warnings in 1.42s
147 passed, 111 warnings in 4.79s
✓ 48 manual execution, 14 invalid config, 2 annualization cases
✓ 4 pass/fail precision boundary cases
✓ paritas JS ↔ Python cocok: 9 kasus, 420 trade, 30000 bar
fixture.csv  : 30000 bar M15
expected.json: 9 kasus, 420 trade
```

Warning adalah deprecation pada kode dan tes engine existing. Parity runner
memeriksa semua fill per trade. Jumlah 487 juga dihitung dari golden fixture.

```sh
python -m pip install -r requirements-data.txt
python -m pytest tests/ -q
python -m pytest tests/data_pipeline -q
node web/tests/engine_regression.mjs
node web/tests/parity.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
bash web/build.sh
python scripts/check_dataset_commit.py
```

Tes teknik memakai harga yang dihitung manual. Cakupan termasuk layout BI5,
scaling eksplisit, fixed EST, DST ambiguity, identity duplicates, spread,
OHLC, negative dan non-finite prices, invalid sizes, partial coverage,
missing raw, verified closure, cutoff, OHLC dan median spread M5, alignment
M15/H1/H4, as-of availability, prefix invariance, corrupt/interrupted download,
resume serta Retry-After, immutable raw checksum, manifest integrity,
deterministic replay, DuckDB comparison dan loader parity. Replay HistData
asli dijalankan secara terpisah dan bersifat privat. Qualifikasi BI5 asli,
kalender penuh, dan cross-provider pada dua feed nyata masih terbuka.

GitHub Actions menyelesaikan guard, dependensi pin, tes Python, paritas JS
dan fixture freshness pada kandidat kode. Workflow melewati build/deploy
untuk event PR. Build lokal sudah dijalankan. [GitHub Actions 46692996445](https://github.com/2013tib-droid/Xauusd/actions/runs/46692996445).

Uji guard dengan alternate Git index menambahkan path probe
`data/raw/probe.parquet` dan menghasilkan exit 1. Git index branch dan
working tree dataset tetap bersih dari probe.
