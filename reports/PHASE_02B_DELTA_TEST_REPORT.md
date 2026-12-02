# Phase 02B · Delta Test Report

Kandidat lama `46444ee36e05b630dedeea3fc158b972adfa3fe9`.
Kandidat revisi `6410c619bb7219bf0172dfec108078dfc139a9c1`.
Snapshot `370fb58caba9cf6f01c60d85545bca2813fe4749` memuat source dan tes
kandidat lama serta manifest pilot. Reproduksi menggunakan snapshot ini
pada worktree terpisah dan hanya menambahkan file tes QA.

## Hasil eksekusi

| Pemeriksaan | Hasil |
|---|---|
| Python baseline tanpa file delta | `147 passed, 111 warnings in 8.80s` |
| Reproduksi kandidat lama | `8 failed, 2 passed, 4 deselected, 16 warnings in 1.26s` |
| Tes delta kandidat revisi | `14 passed, 16 warnings in 4.19s` |
| Python suite kandidat revisi | `161 passed, 127 warnings in 3.86s` |
| JS regression | 68 kasus lulus |
| Engine parity | 9 kasus, 420 trade, 487 fill pada golden fixture |
| Golden regeneration | 30.000 bar M15, perubahan fixture kosong |
| Dataset commit guard | Exit 0 |
| Static Pages build | Exit 0 |
| CI kandidat | Job `uji` sukses. Build/deploy dilewati untuk event PR. [GitHub Actions 46775618574](https://github.com/2013tib-droid/Xauusd/actions/runs/46775618574) |
| Replay pilot | [Hasil dan perintah clean rebuild](PHASE_02B_REPLAY_VERIFICATION_REPORT.md) |

Peringatan adalah deprecation pandas pada loader/engine Phase 02A dan tes.
Tes baru menjalankan jalur lama pada fixture tambahan. Output Node:

```text
✓ 48 manual execution, 14 invalid config, 2 annualization cases
✓ 4 pass/fail precision boundary cases
✓ paritas JS ↔ Python cocok: 9 kasus, 420 trade, 30000 bar
fixture.csv  : 30000 bar M15
expected.json: 9 kasus, 420 trade
```

## Reproduksi dan hasil sesudah revisi

| Finding | Kandidat lama | Kandidat revisi |
|---|---|---|
| QA-02B-03 | Tiga tes gagal `DID NOT RAISE ValueError`. Semua memakai dataset dengan satu candle lengkap dan bagian lain tanpa verifikasi kalender. `NOT VERIFIED` berasal dari report aktual. Dua verdict lain diuji sebagai input gate yang eksplisit | CSV accepted ditolak untuk ketiga verdict. `ACCEPTED` lolos pada fixture bebas gap aktif. JSONL diagnostic perlu perintah terpisah dan menyimpan `engine_compatible: false` |
| QA-02B-04 | Dua tes gagal `DID NOT RAISE ValueError`. Dataset fixture lolos acceptance M1 dengan 1/60 missing pada toleransi uji 2%, lalu exporter lama membuang satu bar M5/M15 tanpa memblokir accepted CSV | Kedua ekspor ditolak dengan `unexpected_missing`. Closure maintenance yang tercakup kalender lolos bersama cutoff edge yang tercatat. Sidecar dengan status gap yang dimodifikasi ditolak |
| QA-02B-06 | Tiga tes gagal. `XM-Live` menerima `confirmed_market_closure` dari `XM-Demo`, broker lain, atau XAGUSD | Ketiganya menjadi `unknown_missing_data` dan exit 1. Control dengan scope identik menerima closure. Entri tanpa identitas yang diperlukan ditolak |

Karakterisasi engine dijalankan untuk M5 dan M15. Menghapus candle ke-3
membuat EMA berikutnya berbeda dan menghilangkan true range 4 pada candle
tersebut. Dalam skenario SL, hasil berubah dari SL pada candle yang hilang
menjadi TP berikutnya. Dalam skenario kebalikannya, TP berubah menjadi SL
berikutnya. Time stop dengan `bars_held=2` dan entry setelah sinyal
masing-masing tertunda satu interval wall-clock. Loader Python mengurutkan
CSV yang sengaja diacak, tetapi interval hilang tetap absen. Kedua tes
karakterisasi lulus sebelum dan sesudah revisi. Scheduled closure tetap
diizinkan di ekspor dan engine menghitung bar perdagangan yang tersedia.

Pada pilot HistData M1 Maret 2026, percobaan CSV accepted aktual berakhir
`validation failure: accepted CSV requires dataset verdict ACCEPTED` dan
exit 1. Perintah diagnostic menghasilkan **1.368** bar M5 JSONL dengan
verdict `NOT VERIFIED` dan flag `engine_compatible: false`.

## Reproduksi

Dari checkout kandidat revisi dengan Python 3.12 dan Node.js:

```bash
python -m pip install -r requirements-data.txt
python -m pytest tests/ -q
python -m pytest tests/data_pipeline/test_qa_resolution.py -q
node web/tests/engine_regression.mjs
node web/tests/parity.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
python scripts/check_dataset_commit.py
bash web/build.sh

qa_dir=$(mktemp -d)
git worktree add --detach "$qa_dir/before" 370fb58caba9cf6f01c60d85545bca2813fe4749
cp tests/data_pipeline/test_qa_resolution.py "$qa_dir/before/tests/data_pipeline/"
(cd "$qa_dir/before" && python -m pytest tests/data_pipeline/test_qa_resolution.py -q --tb=short \
  -k 'accepted_gate or blocks_missing_active or mt5_cannot or gap_effects')
```

Tes regresi kode tidak menutup blocker sumber/kalender. Verdict pipeline
**REVISION REQUIRED** dan historical dataset **NOT VERIFIED**.
