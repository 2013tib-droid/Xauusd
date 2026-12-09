# Phase 04 — jembatan ke simulator USD 100 dan pemeriksa kesiapan

Status: **IMPLEMENTED — AWAITING VALIDATION**. Semua yang bisa dijalankan sekarang berlabel
SYNTHETIC. Phase 04 tetap **NOT AUTHORIZED**; tidak ada data historis yang disentuh.

## Apa yang ditambahkan

| Komponen | Berkas | Fungsi |
|---|---|---|
| Jembatan | `xauusd/phase04/bridge.py` | Akun replay 03C yang sudah `finish()` → unit `xauusd.smallcap` (trade, skip hulu, pembukuan) |
| Peta skip | `xauusd/phase04/skipmap.py`, `configs/phase04_skip_map.proposal.json` | Alasan REJECTED 03C → BLACKOUT / EXPOSURE_CAP / MISSING_EVIDENCE / NOT_AN_OPPORTUNITY |
| Rantai sintetis | `xauusd/phase04/synthetic.py` | Fixture 03C → sinyal → RiskGate → eksekusi → jembatan → unit, dengan bukti asal yang dibangkitkan ulang |
| CLI | `python -m xauusd.phase04 sintetis` / `kesiapan` | Laporan simulator berlabel SYNTHETIC; daftar prasyarat data aktual |

Paket ini sengaja **di luar** `xauusd/research/`, jadi digest `source_tree` registry walk-forward
yang dibekukan tidak berubah. Satu-satunya perubahan pada kode yang sudah direview adalah
`xauusd/smallcap/synthetic.verify_synthetic`: ia kini juga menerima `BridgedSyntheticStream`,
yang diverifikasi dengan membangkitkan ulang seluruh rantai. Aliran lain tetap ditolak.

## Aturan konversi

Lihat docstring `bridge.py`. Ringkasnya:

- Harga entry dari quote pembuka; harga exit mentah diturunkan dari `executable_gross` 03C, jadi
  P&L unit pada lot 03C sama persis dengan P&L eksekusi 03C (dikunci tes).
- Slippage dan komisi **tidak** ikut di harga unit; simulator menerapkannya dari spec broker.
- Mark adverse/favorable memakai spread terlebar selama posisi terbuka dan dibatasi agar membungkus
  entry/exit. Pembatasan hanya bisa memperburuk adverse.
- `STOP_GAP` → `STOP`. Exit dengan fallback/model atau ambigu → `censored = true`.
- `nights` butuh jam rollover UTC dan hari triple swap secara eksplisit (belum qualified dari broker).
- Pembukuan wajib seimbang: sinyal ber-`entry_at` = ENTRY + REJECTED. Kalau tidak, konversi ditolak.

## Peta skip (keputusan owner D-B16-2)

`configs/phase04_skip_map.proposal.json` adalah **usulan**, `approved: false`. Jalur non-sintetis
menolaknya. Untuk menyetujui: salin ke berkas baru, set `approved: true`, isi `approved_at` dan
`decision_ref`. Setiap alasan penolakan 03C wajib dipetakan; daftar alasannya dikunci tes terhadap
kode sumber 03C, jadi alasan baru di 03C akan memerahkan CI sampai petanya diperbarui.

## Kesiapan untuk data aktual

```bash
python -m xauusd.phase04 kesiapan --otorisasi F --data-manifest F --kalender-manifest F \
    --skip-map F --spec F
```

Kode keluar 0 hanya bila P1–P7 semuanya PASS. Hari ini: P1–P6 BLOCKED, P7 (holdout terkunci) PASS.

Skema minimum berkas owner:

```json
// otorisasi Phase 04
{"scope": "PHASE04_HISTORICAL_VALIDATION", "authorized_by": "...", "authorized_at": "YYYY-MM-DD",
 "decision_ref": "...", "development_window_end": "<= 2025-01-01", "holdout_access": false}

// manifest kualifikasi data dan kalender (path relatif terhadap berkas manifest)
{"qualified": true, "reviewer_independent": true, "files": {"ticks/2020-01.parquet": "<sha256>"}}
```

Walaupun berkas owner lengkap, **P6 tetap BLOCKED**: `qualification_gate` 03C menolak sumber
non-sintetis. Membukanya adalah perubahan kode terpisah yang baru boleh dibuat sesudah otorisasi,
dan harus dicatat sebagai delta re-freeze.

## Batas yang diketahui

- Fixture 03C sintetis berakhir mendadak, jadi semua trade sintetis keluar lewat `DATA_GAP`
  (censored). Jalur STOP/TARGET/skip diuji dengan akun buatan di `tests/test_phase04_bridge.py`.
- Di USD 100 dengan spec ilustratif, semua peluang sintetis ter-skip `MIN_LOT`. Itu fakta §3.2,
  bukan bug.
- Belum ada pemanggil `run_fold` yang menjembatani pemenang fold: registry sintetis tidak punya
  pemenang (jumlah trade di bawah minimum seleksi). Jembatan bekerja pada akun replay apa pun,
  jadi penyambungannya ke `run_fold` dilakukan saat Phase 04 diotorisasi.
