# Phase 02A · Paritas Python dan JavaScript

- Baseline `6511205061b80957da9a57e21801b82508137689`
- Candidate engine `89e771030daee622fa8e9a467afe89f7cc54de3e`
- Draft [PR #6](https://github.com/2013tib-droid/Xauusd/pull/6)

Pada pengujian ulang untuk handover, `node web/tests/parity.mjs` selesai dengan exit code 0 dan mencetak hasil berikut.

```text
✓ 26 manual execution, 14 invalid config, 2 annualization cases
✓ paritas JS ↔ Python cocok: 9 kasus, 420 trade, 30000 bar
```

Python dan JavaScript lulus 26 skenario dengan nilai harapan yang sama dan dihitung manual dalam `web/tests/engine_cases.json`. Setiap runtime juga menjalankan 14 kasus konfigurasi invalid dan 2 kasus annualization. Skenario M5 menguji satu eksekusi BE menggunakan timestamp 5 menit. Bukti ini independen dari golden output yang dihasilkan Python.

Golden fixture existing memakai 30.000 candle M15 dan menguji Breakout, Trend, serta SMC pada tiga konfigurasi existing. Candidate cocok pada 9 kasus dengan 420 trade, 483 fill exit dan 3.638 sampel balance/equity. Perbandingan mencakup waktu entry dan exit, jumlah lot, alasan exit, risiko, R, komisi, gross dan net P/L, serta ringkasan performa. Kurva disampel tiap 97 candle, pada candle entry dan fill, dan pada candle terakhir. Harga dan P/L mentah ditoleransi hingga `1e-6`, R hingga `1e-9`, ringkasan yang sudah dibulatkan hingga `0.011`. Waktu dan alasan dibandingkan secara persis.

Rekonsiliasi pada skenario manual memeriksa bahwa net trade = gross − komisi = jumlah net fill, lot entry = jumlah lot exit, serta equity dan balance akhir = modal awal + jumlah net trade. Sampel nilai mengambang dan partial memeriksa pemisahan kurva sebelum akhir data.

```bash
python -m pytest tests/test_phase_02a.py -q
node web/tests/engine_regression.mjs
node web/tests/parity.mjs
python web/tests/make_fixture.py
git diff --exit-code -- web/tests/
```

Jumlah trade baseline 529 dan candidate 420 adalah keluaran fixture diagnostik yang sama. Perubahan count dipengaruhi aturan eksekusi, RR, dan sizing. Fixture digunakan untuk paritas mekanik. Independent Quantitative QA perlu menilai asumsi fill dan risiko secara terpisah. Lihat [hasil tes](PHASE_02A_TEST_REPORT.md) dan [batasan](PHASE_02A_KNOWN_LIMITATIONS.md).
