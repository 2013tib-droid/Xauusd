# Periksa candle sintetis pertama

Ikuti [instalasi](INSTALLATION.md), lalu jalankan dari akar repositori.
Contoh ini bekerja di memori tanpa broker, MT5, OAuth atau data privat.

```bash
python -m examples.oss.candles
```

Keluaran acuan untuk fixture v1.0.0

```text
SYNTHETIC london_expansion v1.0.0 M15 | 321 candle
2026-03-26T00:00:00+00:00 -> 2026-03-29T08:15:00+00:00
Hasil sintetis tidak memiliki nilai prediktif atau profitabilitas.
```

[Contoh](../../examples/oss/candles.py) memeriksa bahwa setiap candle
berdurasi 15 menit, bersambung dengan candle berikutnya dan tersedia
tepat saat ditutup. Rentang UTC dimulai saat candle pertama dibuka
dan berakhir saat candle terakhir ditutup. Semua waktu dibuat oleh generator.

Uji berikut memeriksa kapan fitur H1 boleh terlihat pada M5 dan M15.

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_phase_03b.py::test_h1_as_of_and_contiguous_partition
```

Harapkan `2 passed`. Pesan bahwa `web/quantlab/dist` belum dibangun hanya
menyangkut tes dashboard dan tidak memengaruhi uji ini. Jika hasil berbeda, ikuti [prosedur reproduksi](REPRODUCIBLE_RESEARCH.md)
sebelum menarik kesimpulan.
