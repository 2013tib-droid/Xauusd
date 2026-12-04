# Phase 02B · Kompatibilitas engine

Perbandingan memakai loader Python `xauusd.data.load_csv` dan JS
`parseCsv` di `web/js/data.js`. Kedua file dan execution paths Phase 02A
identik dengan baseline terintegrasi.

- Header `Datetime,Open,High,Low,Close,Volume`.
- Timestamp `YYYY-MM-DD HH:MM:SS` dengan waktu open UTC.
- Input Python `source_tz=UTC` dan JS `sourceOffsetHours=0`.
- Open, high, low dan close adalah bid. Tick feed memakai quote count untuk
  Volume. Bid-only M1 memakai field kosong untuk volume yang unavailable.
- Ekspor memeriksa calendar-verified completeness dan availability pada
  cutoff. Sidecar menyimpan gap, cakupan, checksum, dataset release dan asumsi eksekusi.

Pada fixture offline, 4 bar M5 dan 1 bar M15 diverifikasi per replay di
kedua loader. Timestamp, OHLC, quote count, jumlah bar dan ordering cocok
100% pada fixture tersebut. Tes tambahan memastikan M1 bid-only tersimpan
dalam dua hari kalender dan dimuat Python dengan volume NaN. Pemeriksaan
Node terhadap CSV yang sama menghasilkan dua bar berurutan dengan volume NaN.
Regresi engine
existing tetap 9 kasus lintas runtime, 420 trade dan 487 fill.

Ekspor accepted dari pilot HistData menunggu kalender tervalidasi. Harga
ask dan spread historis berada pada layer canonical. Engine Phase 02A
tetap memakai model spread tetap. Simulasi variable spread menjadi kandidat
phase berikutnya. Tidak ada temuan loader yang memerlukan patch pada fase ini.

```sh
python -m pytest tests/data_pipeline/test_pipeline.py -q -k 'export_parity or empty_volume'
node web/tests/parity.mjs
```

Uji ekspor pada window riil M1 HistData Maret 2026 mengembalikan exit 1
dengan pesan `no complete calendar-verified candles available at the cutoff`.
Hasil ini konsisten dengan kalender default yang belum memiliki bukti.
