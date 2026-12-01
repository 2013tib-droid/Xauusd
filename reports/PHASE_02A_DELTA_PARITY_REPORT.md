# Phase 02A · Delta Python–JavaScript Parity

- Sebelum patch `89e771030daee622fa8e9a467afe89f7cc54de3e`
- Kandidat engine revisi `355673b9dcbcc536d1f6853faa1a42bc56bd0f4b`
- Branch `feature/quantlab-phase-02a-engine` · [Draft PR #6](https://github.com/2013tib-droid/Xauusd/pull/6)

Kedua runtime menggunakan 48 skenario eksekusi manual dari `web/tests/engine_cases.json`, termasuk 22 skenario delta. Keduanya juga menguji 14 konfigurasi invalid, annualization M5/M15, dan 4 boundary assertions verdict. Total 68 skenario per runtime. Hasil manual menguji urutan fill, lot, timestamp, P/L, R, dan admission setelah pergantian periode. Ekspektasi dihitung dari harga, ukuran lot, biaya, dan ambang yang ditentukan pada setiap kasus.

Golden fixture M15 existing mencakup 30.000 candle dengan 9 kombinasi konfigurasi dan strategi. Kandidat yang diaudit menghasilkan 420 trade dengan 483 fill. Kandidat revisi menghasilkan 420 trade dengan 487 fill dan 3.638 sampel balance/equity. Urutan dan timestamp fill, alasan exit, posisi, biaya, R, dan kurva kandidat cocok lintas runtime. Parity runner sekarang juga membandingkan verdict yang dihitung dari summary mentah.

Toleransi absolut adalah `1e-6` untuk nilai ledger dan sampel kurva, `1e-9` untuk trade R, serta `1e-7` untuk summary. Serialisasi golden summary memakai hingga delapan desimal agar fixture stabil. Verdict fixture dihitung sebelum serialisasi. Uji ambang manual mempertahankan nilai mentah dan membuktikan tiga penolakan dan penerimaan tepat pada ambang secara terpisah.

```text
✓ 48 manual execution, 14 invalid config, 2 annualization cases
✓ 4 pass/fail precision boundary cases
✓ paritas JS ↔ Python cocok: 9 kasus, 420 trade, 30000 bar
```

```bash
python -m pytest tests/test_phase_02a.py -q
node web/tests/parity.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
```

Fixture pasar sintetis existing tetap identik secara byte. Paritas mengukur konsistensi implementasi pada cakupan pengujian yang disebutkan. Review independen perlu menilai asumsi fill, gap, dan alokasi kalender yang dicatat dalam [laporan resolusi](PHASE_02A_QA_RESOLUTION_REPORT.md). Lihat [hasil dan reproduksi baseline–revisi](PHASE_02A_DELTA_TEST_REPORT.md).
