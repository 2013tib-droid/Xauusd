# Forward test dan live 0,25% — evaluator gerbang §8

Status: **IMPLEMENTED — AWAITING VALIDATION** (belum pernah dijalankan atas jurnal sungguhan).

Tahap 11 roadmap = TRADING_PLAN §8 langkah 2–4. Alat ini membaca jurnal manual dan memberi verdict.
Ia tidak terhubung ke broker dan tidak menaruh order. Keputusan naik tahap tetap di tanganmu.

## Alur

```bash
# 1. Tahap 1: backtest + ringkasan terbaca mesin (jendela development saja)
python3 -m xauusd.run --data data/XAUUSD_M15.csv --source-tz Europe/Athens --strategy all \
    --until 2023-01-01 --summary-json hasil/backtest.json

# 2. Tahap 2: forward test di demo, jurnal diisi tiap trade (format journal/template.csv)
python3 -m xauusd.forward --jurnal journal/forward.csv --strategi trend --tahap demo \
    --acuan hasil/backtest.json --equity 1000 --out hasil/forward

# 3. Tahap 3: live risiko 0,25% (--equity wajib)
python3 -m xauusd.forward --jurnal journal/live.csv --strategi trend --tahap live025 \
    --acuan hasil/backtest.json --equity 1000 --out hasil/live025
```

Kode keluar: 0 LOLOS, 4 BELUM CUKUP DATA, 5 GAGAL (turun satu tahap), 2 input tidak sah.

## Yang diperiksa

| Syarat | Sumber | Catatan |
|---|---|---|
| Acuan backtest lolos tahap 1 | §8.1 | PF ≥ 1,3, DD ≤ 15%, expectancy > 0,15R, ≥ 200 trade. Acuan sintetis ditolak. |
| ≥ 30 trade strategi itu | §8.2, §8.3 | |
| ≥ 1 bulan kalender | §8.2 | Tahap demo saja |
| Kepatuhan efektif ≥ 90% | §8.2, §9 | Baris `Y` yang ternyata melanggar aturan dihitung tidak patuh |
| Deviasi ≤ 30% dari backtest | §8.2 | **Tafsiran konservatif, perlu konfirmasi owner:** expectancy R, win rate dan PF masing-masing |
| Risiko ≤ 0,25% equity | §8.3 | Tahap live025 |

Pelanggaran yang dideteksi otomatis dari jurnal: SL tidak ada / salah sisi (§3.4), RR < 1,5 (§5),
bias H4/H1 berlawanan tanpa smc (§4), jam di luar sesi, sesi tidak cocok dengan jam, breakout/trend
di Asia, Jumat ≥ 21:00, Senin < 12:00, akhir pekan, > 2 sesi sehari (§2), entry sesudah −2R/hari,
−4R/minggu, atau < 1 jam sesudah loss beruntun kedua (§3.4), risiko di atas batas equity berjalan
termasuk 0,5% saat drawdown ≥ 10% (§3.4).

Yang **tidak** bisa dideteksi dari jurnal: SL yang digeser menjauh, averaging, entry sebelum candle
close, dan blackout berita (jurnal tidak memuat kalender). Itu tetap tanggung jawabmu di checklist.

Catatan: baris contoh pertama `journal/template.csv` punya RR 13,9/9,3 = 1,49, sedikit di bawah 1,5.
Evaluator menandainya sebagai pelanggaran §5.
