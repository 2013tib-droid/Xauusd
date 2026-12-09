# Implementasi tahap 10–11 — jembatan Phase 04 dan evaluator forward test

Tanggal: 9 Desember 2026 · Basis: `main` `d439f64` · Branch: `claude/gracious-shannon-1pf59y`
Status komponen: **IMPLEMENTED — AWAITING VALIDATION**. Diuji penulisnya sendiri, bukan QA independen.

Lingkup dipilih agar tidak tumpang-tindih dengan sesi lain yang terbuka per 9 Des 12:00 UTC:
PR #48 (spec broker, kelayakan, `xauusd.diagnostik`, R5.3, log v1.26, `progres.html`), PR #47 (lembar
keputusan), PR #46 (review F0/B16), PR #45 (catatan B1). Sesi ini **tidak** mengubah log master atau
`web/progres.html`; delta untuk sesi koordinator ada di bagian 5.

## 1. Sebelum dan sesudah

| Tahap | Sebelum (`d439f64`) | Sesudah |
|---|---|---|
| 10 · Phase 04 | Simulator USD 100 ada, tetapi tidak tersambung ke keluaran trade 03C (tugas cloud terakhir di §5 v1.23). Pemetaan skip hulu hanya teks keputusan D-B16-2. Tidak ada pemeriksa prasyarat. | Jembatan akun replay 03C → unit simulator, dengan pembukuan peluang yang wajib seimbang. Peta skip terbaca mesin (usulan, `approved: false`) yang dikunci tes terhadap kode 03C. Rantai sintetis ujung-ke-ujung (fixture → sinyal → RiskGate → eksekusi → jembatan → simulator) dengan bukti asal. `python -m xauusd.phase04 kesiapan` menampilkan P1–P7. |
| 11 · Forward/live | Hanya `journal/template.csv` dan teks §8. `xauusd.run` tidak punya keluaran terbaca mesin. | `xauusd.run --summary-json` (verdict tahap 1 + sidik jari data + jendela Phase 04). `python -m xauusd.forward`: audit jurnal §2/§3.4/§4/§5 dan gerbang §8 tahap 2–3. |

Yang **tidak** berubah: `xauusd/research/` (digest `source_tree` beku tetap), engine, indikator,
strategi, metrik backtest, fixture paritas. Gerbang `qualification_gate` 03C tetap menolak sumber
non-sintetis. Holdout tetap terkunci.

## 2. Komponen

| Komponen | Berkas | Tes |
|---|---|---|
| Jembatan + pembukuan | `xauusd/phase04/bridge.py` | `tests/test_phase04_bridge.py` |
| Peta skip | `xauusd/phase04/skipmap.py`, `configs/phase04_skip_map.proposal.json` | idem |
| Rantai sintetis + provenance | `xauusd/phase04/synthetic.py`; kait di `xauusd/smallcap/synthetic.verify_synthetic` | idem |
| CLI sintetis/kesiapan | `xauusd/phase04/pipeline.py` | idem |
| Ringkasan backtest JSON | `xauusd/run.py` (`--summary-json`) | `tests/test_forward.py` |
| Evaluator forward | `xauusd/forward.py` | `tests/test_forward.py` |
| Dokumentasi | `docs/PHASE_04_INTEGRATION.md`, `docs/FORWARD_TEST.md` | — |

## 3. Evidence (lokal, Python 3.13.18; CI memakai pin sendiri)

- `tests/test_phase04_bridge.py` 21 passed; `tests/test_forward.py` 23 passed.
- Mutasi manual: jembatan 5/5 mutan terbunuh (STOP_GAP→STOP, tanda harga exit, arah clamp adverse,
  rollover akhir pekan, flag ambigu). Evaluator 9/9 terbunuh sesudah dua tes batas ditambahkan
  (ambang kepatuhan 90% dan deviasi 30% awalnya lolos dari tes; kini dikunci di kedua sisi).
- Identitas P&L: untuk trade 03C sungguhan pada fixture, `side × (exit − entry) × lot × 100` dari unit
  = `executable_gross` 03C (toleransi 1e-6).
- Probe peninjau simulator tidak berubah: `scripts/b16_review` 124 passed; `scripts/smallcap_qa`
  82 passed / 3 failed, tiga probe usang yang sama dengan baseline v1.25.
- Paritas JS 9 kasus / 420 trade cocok; JS no-lookahead 4.308 pemeriksaan; fixture tidak berubah.
- Regresi penuh `tests/` lokal: 1701 passed, 5 skipped, 3 xfailed (15 menit 52 detik).
- CI hosted `Situs & Uji` (workflow_dispatch di branch ini, SHA `bcfc9b7`): run
  [48301372298](https://github.com/2013tib-droid/Xauusd/actions/runs/48301372298). `uji` success,
  `build` success, `deploy` skipped (hanya di `main`).

Hasil sintetis `python -m xauusd.phase04 sintetis`: 30 peluang di 5 fold, semuanya trade, semuanya
exit `DATA_GAP` (fixture berakhir mendadak) sehingga censored. Di USD 100 dengan spec ilustratif
semua peluang ter-skip `MIN_LOT` di setiap arm 0,5–7%. Ini konsisten dengan amandemen 01 dan
TRADING_PLAN §3.2, dan bukan angka strategi.

## 4. Temuan sampingan

- **F-S1 (INFO).** Baris contoh pertama `journal/template.csv` punya RR 13,9/9,3 = 1,49 (< 1,5 §5).
  Evaluator menandainya. Template tidak diubah; owner bisa memutuskan apakah contohnya dikoreksi.
- **F-S2 (INFO).** Baris contoh ketiga di template ditulis "MELANGGAR: H4/H1 tidak searah", padahal
  strateginya `smc`, yang diizinkan §4 saat bias berlawanan. Pelanggaran sebenarnya hanya checklist `N`.
- **F-S3 (keputusan).** "Tidak menyimpang > 30% dari backtest" (§8) tidak dirinci. Evaluator memakai
  tafsiran terketat (expectancy R, win rate dan PF masing-masing ≤ 30%). Perlu konfirmasi owner.

## 5. Delta untuk sesi koordinator (log master dan `progres.html`)

> **Tahap 10–11 engineering (9 Des, `claude/gracious-shannon-1pf59y`).** Jembatan Phase 04 →
> simulator USD 100 selesai secara engineering: `xauusd/phase04` (di luar `xauusd/research`, digest
> beku tidak berubah), peta skip D-B16-2 terbaca mesin (usulan, belum disetujui), rantai sintetis
> ujung-ke-ujung, dan `python -m xauusd.phase04 kesiapan` (P1–P6 BLOCKED, P7 PASS). Tahap 11:
> `xauusd.run --summary-json` dan `python -m xauusd.forward` (gerbang §8 tahap 2–3, audit jurnal).
> Status keduanya IMPLEMENTED — AWAITING VALIDATION. Tugas cloud "sambungkan simulator ke keluaran
> Phase 04" (§5 v1.23) selesai. Keputusan owner baru: F-S3. Verdict tidak berubah: Phase 04 NOT
> AUTHORIZED, profitabilitas UNKNOWN, paper dan live NO-GO.

## 6. Masih membutuhkan owner (tidak bisa diselesaikan dari cloud)

| # | Butir | Membuka |
|---|---|---|
| O1 | Otorisasi tertulis Phase 04 (skema di `docs/PHASE_04_INTEGRATION.md`) | P1, lalu perubahan kode P6 |
| O2 | Data tick bid/ask berkualifikasi + manifest (tahap 9: hak data, pilot, kualifikasi) | P2 |
| O3 | Kalender berita point-in-time berkualifikasi | P3 |
| O4 | Setujui atau ubah peta skip (D-B16-2) | P4 |
| O5 | Spec broker qualified (C1–C3, B17; ekspor MT5 di laptop) | P5 |
| O6 | Konfirmasi tafsiran deviasi 30% (F-S3) | Evaluator forward |
| O7 | Backtest tahap 1 atas data MT5 sendiri dengan `--until 2023-01-01 --summary-json` | Acuan forward test |
| O8 | Jurnal forward test demo ≥ 1 bulan / 30 trade | Tahap 11 |

Tahap 7–9 (laptop, pilot realtime 2 jam, akuisisi historis) tetap butuh tindakan dan izin owner.
Tidak ada yang di sesi ini membuka gerbang tersebut.
