# Handoff QA independen — simulator akun USD 100 (RQ-01)

> **Diperbarui 8 Des 2026 (v1.23):** pin di dokumen ini sudah usang. Kode yang ditinjau kini ada di `main`.
> Pakai [handoff gabungan B1/B16](XAUUSD_INDEPENDENT_REVIEW_HANDOFF_B1_B16.md) di commit `933cce5`.

**Kandidat:** `88ab68a` di `claude/xauusd-quantlab-takeover-eb6z1c`. Penulis: Claude (engineering sementara). Belum
ada QA independen. Self-test penulis tidak dihitung sebagai QA.

## Lingkup

`xauusd/smallcap/` (spec, units, simulate, bootstrap, run, synthetic), `tests/test_smallcap.py` (19 tes),
`tools/owner/export_mt5_symbol_spec.py` + `tests/test_owner_mt5_export.py` (3 tes), dan
`configs/smallcap_spec.illustrative.json`. Engine backtest, indikator, strategi dan fixture paritas web tidak
berubah. `make_fixture.py` tidak menghasilkan diff.

## Yang diminta dari peninjau

1. **Kesetiaan ke preregistrasi.** Bandingkan setiap baris di [dokumen simulator](../docs/SMALL_CAPITAL_SIMULATOR.md)
   dengan [preregistrasi](XAUUSD_SMALL_CAPITAL_PREREGISTRATION.md). Tandai setiap tafsiran, terutama:
   (a) bootstrap mengambil sampel dari trade yang dieksekusi per arm; (b) HWM dinaikkan oleh mark terbaik sebelum
   mark terburuk; (c) stop-out dieksekusi di mark terburuk; (d) stress spread yang memicu stop baru → censored.
2. **Angka tangan.** Ulangi perhitungan `test_hand_computed_long_target` (USD 104,20) dan
   `test_hand_computed_short_stop_with_commission` (USD −6,81) tanpa membaca kode.
3. **Adversarial.** Coba (i) unit dengan `entry_spread` 0 dan stop tepat 1 tick; (ii) aliran dengan satu segmen
   berisi < 5 unit; (iii) leverage sangat rendah sehingga hanya sebagian arm terkena skip MARGIN; (iv) rate 7% dengan
   gap besar sehingga ekuitas negatif sebelum stop-out; (v) mutasi: hapus floor lot (harus ditangkap
   `test_planned_risk_never_exceeds_budget`), balik urutan cek MIN_LOT/MARGIN, buang batas censored.
4. **Gerbang.** Pastikan `evaluate()` dan CLI menolak input tak-qualified tanpa `--synthetic`, dan label SYNTHETIC
   selalu ada di JSON dan Markdown.
5. **Alat MT5.** Pastikan skrip ekspor tidak memanggil fungsi trading dan tidak menulis login, nama, server atau
   email (tes memakai MT5 palsu; uji native ada di checklist owner).

## Perintah

```bash
git checkout 88ab68a
python3 -m pytest tests/test_smallcap.py tests/test_owner_mt5_export.py -q
python3 -m pytest tests/ -q && node web/tests/parity.mjs
python3 -m xauusd.smallcap.run --synthetic --paths 2000 --out /tmp/smallcap
```

Hasil penulis (Linux, Python 3.12): 22/22 tes baru lolos; `tests/` 366 passed / 3 xfailed; paritas cocok.

## Di luar lingkup

Kualitas strategi, data historis, kalender, dan spec broker yang sebenarnya. Simulator ini belum boleh dijalankan
pada data nyata sampai Phase 04 diotorisasi.

## Tambahan v1.21 (amandemen 01)

`initial_equity` sekarang mengalir dari CLI ke simulasi. Fungsi baru `required_equity()` dan tiga tes ditambahkan
(25 tes baru secara total). Peninjau diminta memeriksa juga:
- ambang 50% dan "di atas modal awal" diskalakan, bukan tetap USD 50/100;
- ekuivalensi rasio antara kontrak kecil dan modal besar;
- tabel modal minimum di [amandemen 01](XAUUSD_SMALL_CAPITAL_PREREG_AMENDMENT_01.md) cocok dengan rumusnya.
