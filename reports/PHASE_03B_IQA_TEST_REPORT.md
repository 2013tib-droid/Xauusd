# Phase 03B-IQA — Evidence and reproducibility

| Pemeriksaan | Hasil |
| --- | --- |
| Kandidat asli dan provenance | Parent sama dengan baseline disetujui. Artefak asli 15669129128 cocok dengan digest GitHub. Registry 70 replay direproduksi byte-identik. |
| Baseline Python | 264 lulus pada kandidat asli. |
| Reproduksi adversarial sebelum patch | Sembilan tes awal gagal. Fixture dua minggu dikonfirmasi terpisah memberi delapan gap salah kategori dan nol H1 siap pada masing-masing M5 dan M15. Probe malformed OHLC juga mereproduksi exception. |
| Kandidat revisi | 67 tes adversarial IQA dan 331 tes Python total lulus. |
| JavaScript legacy | Lulus 48 manual execution, 14 invalid config, dua annualization, empat precision boundaries, dan 9 golden parity cases dengan 420 trade sintetis pada 30.000 bar. |
| Fixture dan guard | Golden fixture legacy diregenerasi byte-identik. Build Pages, pemeriksaan raw dataset, dan perlindungan file baseline lulus. |
| Updated registry | 90 replay. Sebanyak 70 skenario legacy memiliki hash fixture, hitungan keputusan dan sumber, fill, serta status akhir yang sama. Hash trace berubah karena presisi numerik. Tambahan 20 replay menguji kalender terjadwal dengan dan tanpa slot hilang. |

Median atau rerata hasil pasar tidak dihitung. Uji M1/tick mencakup dua arah, dua timeframe, dan dua urutan sentuhan. Pada empat kasus target-first, oracle M1 dan tick mengembalikan target, sementara agregasi M5/M15 memilih stop. Pada empat kasus stop-first, ketiganya memilih stop. Oracle sizing Decimal mencakup dua arah, lima saldo, dua profil biaya, dan kasus rounded cap. Fixture PnL memisahkan biaya pra-fill, marking sesudah fill, dan biaya yang terealisasi saat SL. Oracle indikator Decimal memeriksa setiap observasi selama 71 candle termasuk tie DM, seed Wilder, rail Bollinger, dan Donchian eksklusif.

Pada kalender sintetis dengan 14 hari, masing-masing M5/M15 menghasilkan setidaknya satu reclaim S01 sesudah warmup. S05 merutekannya ke S01. Kalender memuat jeda harian, dua akhir pekan, dan satu hari libur rekaan. Pada varian data loss, hanya satu slot dihilangkan. Tes memeriksa reset H1 dan cakupan gap penuh. Tes provenance menolak closure yang belum dipublikasikan. Kedua DST boundary diuji pada konstruksi range Asia, termasuk satu slot hilang dan expiry. Tes event memeriksa late candle, delayed exit, invalid/missing/late quotes, duplikat, konflik harga, perubahan suffix, dan cuplikan prefix pada cutoff berbeda.

Config SHA-256 `6779bd7d4fefd41ed345f353bce7e1ab512c00783c73e7515e2435714eac6ad2`. SHA-256 registry asli `d28550dffb0921ea08e05066f105b6b4fffdfd3d30292e35c49db666e2af80e4`. SHA ZIP artefak asli `606db39b7d50daf7b49a4a0d2180b3baae5b0c5d39babb19ba07e937ca2eec08`. Warning deprecation Pandas tetap berasal dari kode legacy.

## Reproduksi

```bash
python -m pip install -r requirements-data.txt jsonschema==4.26.0
export PYTHONTZPATH=''
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
original=cc58fcf5732d23196eb13f0b31852509fc5683ef
revised="$(git rev-parse HEAD)"
python -m pytest -q tests/ scripts/test_phase_02b_alt2.py
node web/tests/parity.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
python scripts/check_dataset_commit.py
python -m xauusd.research.synthetic_closures --source-sha "$revised" \
  --original-sha "$original" --output /tmp/updated-experiment-registry.json
git diff --binary --full-index "$original" "$revised" > /tmp/candidate.diff
```

CI mereproduksi registry asli dari tree SHA asli, lalu membangun exact diff dan registry revisi pada SHA run. [Workflow IQA](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-03b-iqa.yml)
