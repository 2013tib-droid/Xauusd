# Phase 02A · Delta Test

- Sebelum patch `89e771030daee622fa8e9a467afe89f7cc54de3e`
- Kandidat engine revisi `355673b9dcbcc536d1f6853faa1a42bc56bd0f4b`
- Branch `feature/quantlab-phase-02a-engine` · [Draft PR #6](https://github.com/2013tib-droid/Xauusd/pull/6)

## Hasil aktual

| Pemeriksaan | Kandidat yang diaudit + tes delta | Kandidat revisi |
|---|---|---|
| Seluruh suite Python | 16 gagal, 107 lulus, 111 warning | 123 lulus, 111 warning |
| Regresi JavaScript | 16 gagal dalam replay diagnostik yang mengumpulkan assertion per kasus | 68 lulus: 48 eksekusi manual, 14 konfigurasi invalid, 2 annualization, 4 ambang verdict |
| Paritas fixture | Golden original cocok pada 9 kasus, 420 trade dan 483 fill menurut pemeriksaan Phase 02A | 9 kasus, 420 trade, 487 fill, 3.638 sampel kurva |
| Regenerasi fixture | — | `git diff --exit-code -- web/tests/` lulus setelah regenerasi |
| CLI backtest | — | `--strategy all` menjalankan Breakout, Trend, dan SMC serta mengekspor ledger |
| CLI briefing | — | Fixture M15 dan input makro DXY menghasilkan laporan HTML |
| Build dan dashboard | — | Build statis dan Chromium headless lulus untuk upload CSV, run, tab Trend, grafik balance/equity, serta ekspor CSV. Event `pageerror` kosong. |

Peringatan pytest adalah deprecation pandas dari jalur data dan tes existing. Smoke memakai fixture teknik existing, tanpa dugaan profitabilitas. Build lokal memvalidasi artefak Pages.

## Bukti gagal sebelum patch dan lulus sesudahnya

| Temuan | Kegagalan yang muncul sebelum pada masing-masing runtime | Ekspektasi yang lolos sesudah |
|---|---|---|
| QA-01 | 5 kasus. BUY/SELL partial + TP dan open gap melalui dua limit memberi +200 alih-alih +150. Open gap ke partial lalu SL memberi −100 alih-alih 0. Counter minimum lot tetap 0 alih-alih 1. | +50 dari 0,25 lot partial dan +100 dari lot residual. Open partial lalu SL memberi +50−50 = 0. Minimum lot 0,01 tetap utuh di TP dan block tercatat sekali. Skenario kontrol SL-first, adverse gap, serta partial tepat pada harga TP juga lulus. |
| QA-02 | 6 kasus. BUY/SELL close invalid, close tepat di BE, BE mahal, retry yang terhenti terlalu dini, serta pending market exit yang berubah label menjadi `be_stop`. | BUY example tetap SL awal dengan −100. SELL spread 0,50 memeriksa ask close 100,30 dan tetap SL awal. Dengan komisi USD 250 per lot dan slippage USD 0,25 per oz, BUY entry 100,25 memiliki BE 103,00. High/close 102,50 tidak mengizinkan amendemen dan stop 97,75 memberi −100. BE SELL valid yang kemudian gap terisi di ask open + slippage, bukan harga BE. Stop BE aktif dari candle sebelumnya tetap dapat mendahului pending market exit pada open. |
| QA-03 | 2 kasus. Pergantian hari WIB dan minggu ISO WIB sama-sama salah menerima trade kedua pada ambang 0,50R. | Partial +50 / 100 = +0,50R masuk periode awal. Residual −50 / 100 = −0,50R masuk periode akhir dan memblokir entry. Limit 0,60R menerima entry. Kontrol gap −75 / 100 = −0,75R menerima entry pada limit 0,90R. Jika total trade −0,25R dibukukan lagi di final exit, entry kontrol itu akan salah diblokir. |
| QA-04 | 3 kasus. PF 1,2996 dibulatkan ke 1,300, DD 15,004% ke 15,00%, dan expectancy 0,14996R ke 0,1500R. | Masing-masing fixture berisi 200 trade. Setiap nilai yang melampaui batas gagal karena satu alasan. Ketiga metrik tepat pada threshold lulus. |

## Reproduksi revisi

```bash
python -m pip install -r requirements.txt
python -m pytest tests/ -q
node web/tests/engine_regression.mjs
node web/tests/parity.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
bash web/build.sh
python -m xauusd.run --data web/tests/fixture.csv.gz --strategy all --equity 50000 \
  --slippage 0.10 --export /tmp/xau-qa-delta-ledger.csv
python -m xauusd.now --data web/tests/fixture.csv.gz --source-tz UTC \
  --now 2026-11-13T12:00:00Z --macro DXY=99.30:-0.25 --out /tmp/xau-qa-delta-brief.html
```

Untuk dashboard, layani hasil build dengan `python -m http.server 3000 -d _site`. Ekstrak fixture dengan `gzip -dc web/tests/fixture.csv.gz > /tmp/xau-fixture.csv`. Unggah CSV, pilih UTC dan M15, atur equity 50.000 dan slippage 0,10, jalankan, lalu buka tab Trend. Periksa tile Gross P/L, grafik balance dan equity, serta header CSV ekspor.

## Reproduksi kandidat lama

Dari working tree revisi, salin hanya tes delta ke worktree kode kandidat lama. Pytest melaporkan semua 16 kegagalan. Runner Node standar berhenti pada assertion pertama (BUY +200 vs +150). Untuk memperoleh hitungan lintas kasus saat audit, replay diagnostik lokal membiarkan tiap blok kasus melanjutkan setelah mencatat kegagalan.

```bash
qa_before=/tmp/xau-phase-02a-qa-before
git worktree add --detach "$qa_before" 89e771030daee622fa8e9a467afe89f7cc54de3e
cp tests/test_phase_02a.py "$qa_before/tests/"
cp web/tests/engine_cases.json web/tests/engine_regression.mjs "$qa_before/web/tests/"
(cd "$qa_before" && python -m pytest tests/ -q --tb=short)
(cd "$qa_before" && node web/tests/engine_regression.mjs)
```

Lihat [root cause, kebijakan, dan risiko residual](PHASE_02A_QA_RESOLUTION_REPORT.md).
