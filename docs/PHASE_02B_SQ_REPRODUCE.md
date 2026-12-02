# XAUUSD Phase 02B-SQ · reproduksi offline setelah pemasangan dependensi

- Kandidat kode `6410c619bb7219bf0172dfec108078dfc139a9c1`.
- Baseline replay `370fb58caba9cf6f01c60d85545bca2813fe4749`.
- Gunakan Python 3.12, Node 22 (CI) atau Node 24 (runtime qualification), serta Bash dan Git lokal.
- ZIP memuat snapshot file kandidat, fixture sintetis, tes, golden fixture dan metadata replay. Paket memerlukan akses ke registry Python untuk instalasi awal atau wheel yang sudah tersedia secara lokal.

Ekstrak ke direktori kosong dan jalankan dari direktori yang berisi `SHA256SUMS`.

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

`git init` membuat indeks lokal untuk guard. Sumber berasal dari ZIP dan tidak memerlukan remote. Pembuatan fixture memakai harga sintetis dengan seed tetap. Referensi historis yang tercantum dalam manifest hanya berupa metadata serta hash.

## Replay historis opsional untuk QA berizin

Jalankan dari direktori paket dan aktifkan virtualenv di atas. Sediakan kelima ZIP HistData privat, dengan nama dan SHA-256 persis seperti `candidate/reports/PHASE_02B_PILOT_MANIFEST.json`. Gunakan dua direktori data yang baru.

```bash
QA_ZIPS=/absolute/path/to/private-histdata-zips
QA_REPLAY=$(mktemp -d)
(cd replay-baseline && python -m scripts.replay_historical_pilot \
    --data-root "$QA_REPLAY/baseline" --raw-directory "$QA_ZIPS")
(cd candidate && python -m scripts.replay_historical_pilot \
    --data-root "$QA_REPLAY/candidate" --raw-directory "$QA_ZIPS" \
    --baseline-root "$QA_REPLAY/baseline")
```

Jika ZIP historis privat tidak tersedia, jalankan suite sintetis. Status penerimaan dataset tetap memerlukan kalender, hak penggunaan, dan bukti coverage historis.

## Regresi langsung dari checkout repository

Dari root checkout branch PR #7, aktifkan Python 3.12 dan Node 22, lalu jalankan perintah berikut. Script memverifikasi identitas kandidat sebelum menjalankan suite, pemeriksaan dataset, regenerasi fixture, dan build statis.

```bash
python -m pip install -r requirements-data.txt
bash scripts/test_phase_02b_sq.sh
```
