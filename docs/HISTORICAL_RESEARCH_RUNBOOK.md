# Runbook riset historis XAUUSD M5/M15 (MAS-D, 15 Des 2026)

Status: **FAIL-CLOSED.** Per 15 Desember 2026 belum ada sel yang READY (0/11). Runbook ini
menjelaskan cara memakai entrypoint `python -m xauusd.riset` begitu gate mulai lulus. Ia tidak
memberi otorisasi apa pun dan tidak mengubah urutan TRADING_PLAN §8 (backtest → demo → live
0,25% → risiko penuh). Hasil sintetis bukan hasil investasi.

## 1. Tiga perintah

```bash
python3 -m xauusd.riset matriks
```

```bash
python3 -m xauusd.riset jalankan --sel R2
```

```bash
python3 -m xauusd.riset sintetis --out hasil/gladi
```

- `matriks` menampilkan status semua sel dan **gate akar** menurut dampak (transitif: gate yang
  menahan R2 juga menahan R3 dan R4). Exit 0 hanya bila semua sel READY, 3 bila ada yang BLOCKED,
  2 bila matriks tidak sah.
- `jalankan --sel <ID>` adalah preflight satu sel. BLOCKED → exit 3 + daftar gate yang belum lulus.
  READY → menulis `pra_jalan.json` (gate, SHA matriks, perintah) dan **tidak** menjalankan
  backtest. Dispatch historis ditambahkan bersama perubahan kode P6, sesudah otorisasi.
- `sintetis` adalah gladi rantai sinyal 03C → eksekusi tick → jembatan Phase 04 → simulator akun
  di M5 dan M15 untuk kelima anak tangga modal. Keluarannya berlabel SYNTHETIC dan ditolak
  sebagai artefak sel.

Argumen gate opsional (sama untuk `matriks` dan `jalankan`): `--checklist`, `--artefak DIR`,
`--mandat-holdout F`, `--otorisasi F`, `--data-manifest F`, `--kalender-manifest F`,
`--skip-map F`, `--spec F`. Semuanya diteruskan ke pemeriksa yang sudah ada.

## 2. Matriks (`configs/research_execution_matrix.json`)

| Sel | Isi | Gate utama |
|---|---|---|
| R0-M15 / R0-M5 | Integritas data development (cekdata / `kualifikasi periksa-m1`) | D-TZ per SHA (B18-M15 / B18-M1) |
| R1-M15 / R1-M5 | Backtest diagnostik development (L5), bukan seleksi | L5, B19-2021, D-02, PROV, B3, M5/M15-DEV, P6 |
| R2 | Walk-forward 12/3 bulan, embargo 1 hari, keluarga 10 kandidat, OOS + DSR/PBO + biaya tick | semua gate data, B17, B5, P1–P7 |
| R3-100 … R3-2000 | Simulator akun: 12 arm × 6 stress, bootstrap 10.000 jalur per anak tangga modal | A:R2, B17, P4, P5, P6 |
| R4-HOLDOUT | Holdout sekali jalan atas seleksi beku R2 | mandat owner, B19-2026, D-01, B18-2023, kode holdout |

Jenis gate: `K:` item checklist `configs/historical_readiness.json` (harus VERIFIED), `P:`
prasyarat `python -m xauusd.phase04 kesiapan` (harus PASS), `A:` artefak sel sebelumnya,
`H:MANDAT` mandat holdout, `C:HOLDOUT` gerbang kode holdout (selalu terkunci di kode saat ini).

Validasi matriks menolak, antara lain: SHA `phase_03c.v2.json`/`phase_03b.v1.json` yang berubah
(ambang tidak bisa dilonggarkan diam-diam), keluarga kandidat ≠ `selection.family_size`, skor
seleksi selain `CLOSED_TRADE_EXPECTANCY_USD`, win rate sebagai kriteria seleksi, arm risiko /
stress / tangga modal yang berbeda dari preregistrasi, anak tangga modal yang dihapus, sel holdout
tanpa mandat atau tanpa seleksi beku, dan sel backtest yang tidak bergantung pada P6.

## 3. Input data (`xauusd.riset.masukan`)

Sel R1/R2 memakai adaptor `ke_input(lilin, tick, tf, jendela=...)` (atau `baca_parquet`) dari
skema `CANDLE` dan `TICK` di `xauusd/data_pipeline/schema.py` ke `walk_forward.Input`. Adaptor:

- wajib stempel UTC eksplisit, bid ≤ ask, OHLC konsisten, dan sisi ask ada;
- menandai lilin `complete=False` bila `is_complete` bukan `True` atau ada flag
  `calendar_unverified` / `partial_candle` / `partial_cutoff`;
- **menolak** (bukan menyaring) baris pada atau sesudah 2025-01-01 dengan `FINAL_HOLDOUT_LOCKED`.
  Dataset campuran validasi+holdout harus dipisah dulu lewat D-01;
- menghasilkan `digest_masukan(rows)` untuk mengikat artefak sel ke input yang dipakai.

Paritasnya dikunci tes: input sintetis yang diserialisasi ke bentuk skema pipeline lalu dibaca
ulang identik dengan aslinya, dan replay 03C menghasilkan trade dan event yang sama.

## 4. Artefak sel

Sel dianggap selesai hanya bila `<artefak>/<sel>/manifest.json` berisi minimal:

```json
{"sel": "R2", "status": "SELESAI", "matriks_sha256": "<sha matriks>", "seleksi_sha256": "<hash seleksi beku>"}
```

Manifest berlabel `SYNTHETIC`, berstatus lain, atau terikat ke matriks lain ditolak. Manifest
ditulis oleh runner sel dari keluaran yang ter-hash, bukan diketik tangan.

## 5. Urutan sesudah gate lulus

1. Owner: D-TZ tertulis per SHA → R0 bisa dijalankan dan menghasilkan bukti M15-DEV/M5.
2. Owner + IQA: L5, B19-2021, D-02, PROV, B3 → R1 (sesudah perubahan kode P6 yang direview).
3. Owner + IQA: B2 tick, XSRC, D-01, B18-2023, B17, B5, P1–P5 → R2.
4. R2 menghasilkan unit OOS beku + manifest → R3 kelima anak tangga, semua dilaporkan.
5. Holdout hanya dengan mandat `HOLDOUT_ONE_SHOT` dan perubahan kode terpisah; satu kali.

Jangan memilih modal, risiko, atau kandidat dari hasil OOS/holdout. Win rate > 60% adalah target
yang dilaporkan, bukan kriteria optimasi.
