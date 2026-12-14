# Acceleration sprint 13 Des 2026 — Workstream B/C (USD 100) dan review independen Q24

Basis `main` `00eac4a` (merge #79, log v1.49), 13 Des 2026. Branch `claude/acceleration-sprint-20261213`.
Nomor log **v1.57**: semula v1.54, dinomori ulang pada 14 Des saat digabung dengan main `8ce6df5` (v1.56, sesudah #82, #84, #85, #87–#91 merge). Nomor v1.54 tidak pernah terpakai di main. Semua kerja di sini cloud Linux, sintetis atau aritmetika spec. Tidak ada data pasar,
backtest historis, holdout, MT5, order, pilot, atau perubahan safety gate.

## 1. Rekonsiliasi dan pembagian kerja

| Sumber | Status saat sprint mulai | Keputusan sprint |
|---|---|---|
| #79 (Native R1 OA-NAT-02) | merge `00eac4a` di tengah sprint | basis branch dipindah ke `00eac4a` |
| #80 (Native R2), #81 (holdout D-01/D-02), #82 (Drive review B7), #84 (OA-NAT-03), #85 (L8/DC-IQA-01) | draft terbuka | tidak disentuh: Drive, holdout, L8/worker timing, MT5 native |
| Codex | menyelesaikan PR terbuka dan konflik | tidak ada merge atau rebase PR lain |
| Q12-F1 `0c169a9`, Q12-F2 `41a08f5` | sudah di main, menunggu review independen | review independen Q24 (sesi ini bukan penulis) |
| Q22-F1, C3, Q23-F1 | terbuka, tanpa pemilik | dikerjakan di sprint ini |

## 2. Critical path menuju Phase 11

Phase 11 di repo = tahap 11 (forward/live, TRADING_PLAN §8: backtest → demo → live 0,25% → risiko
penuh). Rantainya: data historis qualified (B2/B3/B18/B19) → Phase 04 (B5, B17, D-B16, simulator Q12)
→ forward demo (B14) → live. Realtime pilot (L7/L8/B13/B20) dan backup (B4/B7) adalah jalur paralel.

| Kategori | Item |
|---|---|
| A — cloud | Q22-F1, C3, stop-out/margin, validasi jurnal lot, kunci Q23-F1, review Q12-F1/F2 (**dikerjakan di sini**); OA-NAT-03, L8 harness, holdout D-01/D-02 (draft #81–#85, sesi lain) |
| B — native Windows | L8/DC-IQA-01 rerun, W-NAT-08, jam B22, verifikasi OA-NAT-02/03 pada SHA terbit |
| C — data eksternal/MT5 | komisi dan slippage XM tertulis (B17/H4/H9), spec Micro/Cent (tidak ada `GOLDmicro` di akun), pembanding independen B19, tick bid/ask berkualitas (B2), kalender point-in-time (B3) |
| D — otorisasi owner | B5/L5 (diagnostik dan Phase 04), B9 pilot, D-B16-1..3, D6, W-NAT-06/07, amandemen win rate (Q23-F1), klarifikasi wording blackout (Q23-F2) |
| E — menunggu review/merge | #80–#85; hasil sprint ini sendiri (draft PR) |

## 3. Perubahan dan bukti

### 3.1 Q22-F1 — verdict fail-closed di `xauusd.smallcap.kelayakan` (FIX IMPLEMENTED, VERIFIED sintetis oleh penulis)

Akar masalah: `lots_at` dan `evaluate_profile` memperlakukan komisi `null` sebagai nol, lalu profil
berstatus `DIHITUNG` tanpa membedakan baris yang lolos karena biaya diabaikan. Perbaikan:

- `cost_basis` profil dan baris: `LENGKAP` atau `BATAS_BAWAH` (komisi/slippage belum diketahui).
- `verdict` per baris: `TOLAK_MIN_LOT` (pasti — biaya tak diketahui tidak negatif), `TOLAK_MARGIN`,
  `TOLAK_STOP_OUT` (margin level sesudah rugi SL `<=` stop-out), `BERSYARAT` (lolos, tetapi ada biaya,
  margin, atau stop-out yang tak bisa dicek; field `pending` menyebutnya), `LAYAK_ARITMETIKA`
  (semua diketahui, semua cek lolos — tetap bukan kualifikasi atau izin).
- `max_commission_per_side_for_min_lot`: komisi per sisi tertinggi yang masih membuat lot minimum muat.
  Ini angka yang perlu dibandingkan dengan jawaban tertulis XM.
- Margin level sesudah SL juga pada leverage ×0,5 (stress preregistrasi), dilaporkan sebagai flag.
- `breakeven_win_rate` per baris (`--rr`, default 1,5 sesuai §5) dan `max_stop_usd_per_oz_at_min_lot`
  per rate. Yang terakhir hanya informasi; teks keluaran menulis "BUKAN anjuran memperpendek stop".

Field lama (`status`, `min_lot_fits`, `lots`, `required_equity_usd`, `skip`, `margin.usd`) tidak berubah
makna; 52 tes lama (kelayakan, Q12, Q3) lulus tanpa diubah.

### 3.2 C3 — profil Standard `GOLD` dari ekspor owner (DONE, owner-reported evidence)

`configs/smallcap_profiles/xm_standard_gold.export_20261211.json` dibangun dari
`reports/owner_evidence_20261211/mt5/mt5_symbol_spec.json`. Tes mencocokkan field per field: simbol
`GOLD`, USD, kontrak 100, min 0,01, step 0,001, maks 50, leverage 1000, stop-out 20 (`margin_so_so`),
financing 74,75 USD/lot/malam (swap long −74,75 poin × 0,01 × 100, dipakai untuk kedua arah sebagai
asumsi konservatif). Komisi dan slippage tetap `null`; `qualified: false`. Profil `GOLD.i#` diberi
`_superseded_by` dan dipertahankan untuk reproduksi tabel amandemen 01.

Tabel `kelayakan_usd100.txt` milik owner (11 Des) tereproduksi 12/12 angka modal minimum.

### 3.3 Validasi jurnal forward terhadap spek lot (FIX IMPLEMENTED)

`forward.audit(..., spek_lot=...)` menandai lot di bawah minimum, di atas maksimum, atau bukan kelipatan
step sebagai pelanggaran §3.2. Spek tidak lengkap atau tidak konsisten ditolak (`JurnalError`). Tanpa
`spek_lot` perilaku lama tidak berubah. `evaluasi()` tetap fail-closed tanpa acuan qualified.

### 3.4 Q23-F1 — kunci win rate (VERIFIED, status quo dikunci)

`tests/test_q23_winrate_guard.py`: kunci acceptance v2 tetap sembilan ambang tanpa win rate, blok
selection tanpa win rate, skor training = expectancy, dan `select()` memilih kandidat expectancy positif
(40% × 2R) atas kandidat win rate 70% × 0,3R yang expectancy-nya negatif. Mengubah ini butuh
amandemen preregistrasi owner sebelum hasil aktual, bukan menghapus tes.

### 3.5 Review independen Q24 atas Q12-F1/F2

Lihat [laporan Q24](XAUUSD_Q24_Q12_CANDIDATE_REVIEW.md). Peninjau adalah sesi fork terpisah dari penulis
kandidat (Codex), bekerja di worktree sendiri; commit `bc7f826` di-cherry-pick ke branch ini.

- Q12-F1 **ACCEPTED WITH LIMITATIONS**: jalur non-sintetis ditolak tanpa syarat sebelum simulasi
  (manifest berhash benar, subclass dict, gerbang 03C dan `verify_manifest` di-monkeypatch terbuka,
  env var, CLI sebelum membaca berkas). Batas: jalur QUALIFIED INPUT kini kode mati, wajib di-review
  ulang saat Phase 04 dibuka.
- Q12-F2 **ACCEPTED WITH LIMITATIONS**: oracle Fraction independen cocok 100% di ambang grid lot untuk
  fixed/adaptive, komisi 0/0,05, rate 0,5/2/7%, enam stress, 24 jalur sekaligus, exit STOP gap dan
  censored. Asumsi "jalur hidup hanya punya exit biasa" benar (stop-out selalu mematikan jalur).
- **Q24-F1 (baru, MEDIUM)**: multiplier `adaptive` dari drawdown float → di drawdown eksak 10%/20% lot
  0,015 alih-alih 0,011 (36% di atas anggaran); 89/600 kasus ambang optimistis, 0 konservatif.

### 3.6 Perbaikan Q24-F1 (FIX IMPLEMENTED, menunggu review independen)

`1662739`: di dekat ambang (±1e-9) drawdown dihitung ulang eksak (HWM dan saldo Fraction, urutan mark
favorable lalu exit). Strict xfail dilepas tanpa mengubah assertion dan lulus; tes baru HWM-dari-favorable
(600 kasus). Mutan 3/4 terbunuh; mutan "HWM tanpa saldo sesudah exit" lolos karena generator tidak membuat
exit di atas mark favorable — dicatat sebagai residual. Penulis perbaikan = sesi peninjau Q24, jadi perlu
review sesi lain sebelum CLOSED.

## 4. Pengujian

| Uji | Hasil |
|---|---|
| `tests/test_smallcap_kelayakan_verdict.py` (baru) | 21 lulus |
| `tests/test_forward_spek_lot.py` (baru) | 16 lulus |
| `tests/test_q23_winrate_guard.py` (baru) | 4 lulus |
| `tests/test_q24_q12_candidates_review.py` (baru, Q24 + tambahan sprint) | 32 lulus (2 bekas strict xfail Q24-F1 kini lulus) |
| Regresi terfokus smallcap/Q12/Q3/forward/bridge | 261 lulus sebelum validasi jurnal; 128 lulus untuk forward/Q3/Q12 sesudahnya |
| Mutasi manual | kelayakan 6/6, forward 4/4 terbunuh (mutan awal stop-out `<` dan stress leverage lolos; dua tes ditambah, lalu terbunuh) |
| `node web/tests/parity.mjs` | 9 kasus, 420 trade, 30.000 bar cocok (engine/indikator/strategi/metrik tidak disentuh; fixture tidak berubah) |
| `tests/` non-realtime penuh | lihat §4a |

### 4a. Suite penuh

`python3 -m pytest -q tests/ --ignore=tests/realtime` (Python 3.13.18, dependensi CI dari
`requirements-data.txt` dan `requirements-realtime.txt`): **1362 lulus, 3 xfailed** (strict xfail lama di
luar lingkup sprint), 0 gagal, 9 menit 58 detik. Suite ini dikoleksi pada keadaan commit `d39c3dd`
(sebelum cherry-pick Q24 dan perbaikan Q24-F1). Sesudah perbaikan Q24-F1, regresi terfokus
smallcap/Q3/Q12/Q24/forward/bridge/Q23 dijalankan ulang: **313 lulus**. `tests/realtime` tidak
dijalankan ulang karena tidak ada berkas realtime yang disentuh; percobaan pertama suite gagal saat
koleksi karena `pyarrow`/`fastapi` belum terpasang di container (lingkungan, bukan kode), lalu diulang
sesudah dependensi CI dipasang.

## 5. Status sesudah sprint

| Item | Sebelum | Sesudah | Kelas bukti |
|---|---|---|---|
| Q22-F1 (biaya null dianggap nol) | OPEN | **FIX IMPLEMENTED, VERIFIED** (penulis, sintetis) | review independen pending |
| C3 profil Standard `GOLD` | OPEN | **DONE** | ekspor owner-reported, dicocokkan tes |
| Penolakan posisi tak layak (margin, stop-out) | tidak ada | **FIX IMPLEMENTED, VERIFIED** (penulis) | sintetis |
| Validasi jurnal spek lot | tidak ada | **FIX IMPLEMENTED, VERIFIED** (penulis) | sintetis |
| Q23-F1 | OPEN (klarifikasi) | status quo **dikunci tes**; keputusan tetap owner | — |
| Q12-F1 | kandidat menunggu review | **ACCEPTED WITH LIMITATIONS** | independen, sintetis Linux |
| Q12-F2 / Q3-F4 | kandidat menunggu review / parsial | **ACCEPTED WITH LIMITATIONS** (fixed) | independen, sintetis Linux |
| Q24-F1 (adaptive) | — (baru) | **FIX IMPLEMENTED**, review independen pending | sintetis |
| B17 | OPEN | OPEN (profil ada; komisi/slippage tertulis belum) | — |
| B16 / C10 | AWAITING | review Q12 selesai; tinggal D-B16-1..3 (owner) dan review Q24-F1 | — |

Phase: 02A–03C tidak berubah. Phase 04 **BLOCKED / NOT AUTHORIZED** (B2, B3, B5, B17, D-B16 tetap);
komponen simulator USD 100 maju dari "Q12 FAIL" ke "Q12 kandidat diterima dengan batasan, Q24-F1 fix
pending review". Phase 05A–05C tidak disentuh. Tahap 11 (forward): evaluator tetap fail-closed tanpa
acuan qualified; audit jurnal kini memeriksa spek lot. Pilot NO-GO, backup NOT ESTABLISHED, profitabilitas
UNKNOWN.

Critical path terbaru: (1) review independen Q22-F1/Q24-F1 dan merge PR ini → (2) jawaban tertulis XM
untuk komisi/slippage (B17) → (3) keputusan owner D-B16-1..3, D6, amandemen win rate → (4) data historis
qualified B2/B3 dan otorisasi B5 → Phase 04 → demo ≥1 bulan/30 trade (B14) → live 0,25%. Paralel:
L8/DC-IQA-01 (#85), OA-NAT-03/B7 (#84/#82), holdout D-01/D-02 (#81).

## 6. Residual risk

- Profil `GOLD` adalah ekspor demo yang dilaporkan owner, bukan dokumen broker; spread dan swap berubah
  harian. Akun real bisa berbeda dari demo.
- `LAYAK_ARITMETIKA` belum pernah muncul untuk profil nyata karena komisi/slippage belum diketahui; kalau
  XM menjawab, nilai yang dimasukkan tetap owner-reported sampai diverifikasi independen.
- Cek stop-out memakai margin pada harga entry dan rugi sebesar SL terencana. Gap melewati SL, perubahan
  leverage dinamis XM saat berita, dan posisi bersamaan tidak dimodelkan di alat ini (simulator punya
  model gap sendiri).
- Margin dihitung dengan float; batas `<=` dikunci pada nilai yang dilaporkan alat itu sendiri.
- Semua uji Linux. Tidak ada klaim native Windows.

## 7. Pekerjaan owner yang tidak bisa dilakukan di cloud

1. Minta jawaban **tertulis** XM: komisi per lot per sisi untuk `GOLD` di akun Standard, kebijakan
   slippage, swap terkini, apakah ada akun Micro/Cent dengan emas untuk akun ini (B17/C1–C3).
2. Begitu ada jawaban: isi `commission_per_lot_side`/`slippage` di profil `GOLD` lewat PR, lalu jalankan
   `python -m xauusd.smallcap.kelayakan --profile configs/smallcap_profiles/xm_standard_gold.export_20261211.json --equity 100 --price <harga>`.
3. Keputusan tertulis: target win rate >60% sebagai target riset saja, atau amandemen preregistrasi (Q23-F1);
   wording blackout §3.5 vs §7 (Q23-F2).
4. Otorisasi B5/L5, B9; keputusan D-B16-1..3, D6, W-NAT-06/07.
5. Native: lihat runbook L8 (#85) dan OA-NAT-03 (#84) setelah merge; tidak ada tugas native baru dari sprint ini.

## 8. Prompt untuk Claude Code Laptop (opsional, setelah PR ini merge)

```
Repo 2013tib-droid/Xauusd, checkout main terbaru. Jangan buka order, jangan aktifkan trading API,
jangan jalankan backtest historis. Tugas read-only:
1. Bila MT5 tersambung ke XMGlobal-MT5 2 (DEMO): py -3.12 tools\owner\export_mt5_symbol_spec.py --out <folder> --symbol GOLD
   Bandingkan field dengan configs\smallcap_profiles\xm_standard_gold.export_20261211.json; laporkan
   perbedaan (terutama swap_long/swap_short, volume_min/step, margin_so_so, leverage). Jangan ubah profil.
2. Jalankan: py -3.12 -m xauusd.smallcap.kelayakan --profile configs\smallcap_profiles\xm_standard_gold.export_20261211.json --equity 100 --price <harga bid ekspor> --round-trip-cost 0.55
   Simpan keluarannya. Harapan: 12/12 TOLAK_MIN_LOT untuk SL 12/21.
3. py -3.12 -m pytest -q tests/test_smallcap_kelayakan_verdict.py tests/test_forward_spek_lot.py tests/test_q23_winrate_guard.py
4. Tulis hasil ke reports/owner_evidence_<tanggal>/mt5/ dan buka draft PR; jangan merge.
```
