# Q24 — Review independen kandidat Q12-F1 dan Q12-F2

**13 Desember 2026. Verdict independen:** Q12-F1 **ACCEPTED WITH LIMITATIONS**; Q12-F2 **ACCEPTED WITH LIMITATIONS** untuk kebijakan `fixed`; temuan baru **Q24-F1 (MEDIUM)** pada kebijakan `adaptive`, berstatus OPEN.

Basis `origin/main` `00eac4a` (merge PR #79). Kandidat yang ditinjau sudah ada di main: Q12-F1 `0c169a9b9778fb9bce90335a1c7f4d2516f48183` dan Q12-F2 `41a08f5567c4b248f8348b72693c45d56cb6f8e6` (penulis Aziz/Codex). Sesi peninjau adalah sesi Claude Cloud yang terpisah dan bukan penulis kandidat. Lingkup sintetis, Linux, Python 3.13.18. Tidak ada data pasar, holdout, MT5, pilot atau order. Tidak ada kode produksi yang diubah.

## Matriks temuan

| ID | Verdict | Bukti dan batas |
|---|---|---|
| Q12-F1 | **ACCEPTED WITH LIMITATIONS** | `evaluate` non-sintetis selalu berakhir di `_require_historical_qualification()`, yang melempar `PermissionError` **tanpa syarat**: jika gerbang 03C menolak, pesannya meneruskan alasan gerbang; jika gerbang dibuka, fungsi tetap menolak. Probe ditolak sebelum simulasi berjalan untuk: manifest polos dengan hash benar, manifest subclass `dict`, gerbang 03C di-monkeypatch terbuka, serta gerbang dan `verify_manifest` keduanya di-monkeypatch terbuka. CLI ditolak sebelum `load_csv`, `load_manifest` atau `BrokerSpec.load` dipanggil, termasuk saat variabel lingkungan bernada otorisasi diset. Mode `synthetic=True` menolak list `Unit` biasa dan `SyntheticStream` yang isinya diubah meskipun digest bawaannya ikut disesuaikan, karena pembangkitan ulang dari parameter tidak cocok. **Batas:** jalur `QUALIFIED INPUT` kini kode mati. Jalur itu belum pernah diuji terbuka. Saat Phase 04 diotorisasi, pembuka jalur ini wajib di-review ulang secara independen. Trust root untuk reviewer dan otorisasi masih belum ada. Monkeypatch dalam proses tidak dianggap bypass. |
| Q12-F2 | **ACCEPTED WITH LIMITATIONS** | Oracle `Fraction` ditulis ulang langsung dari langkah preregistrasi di docstring `simulate.py`, bukan disalin dari kandidat. Generator membangun stop setiap trade sehingga anggaran berikutnya tepat `k × biaya × step` (k=10 berarti tepat di lot minimum), lalu menggeser stop 0 atau ±0,01 USD/oz. Hasilnya cocok 100% untuk: `fixed` dan `adaptive` × tanpa komisi dan komisi 0,05 × rate 0,5%/2%/7% (12×120 jalur × 12 trade), enam skenario `stress_set()` (6×80 jalur × 10 trade), bootstrap 24 jalur dalam satu panggilan P>1 (cache saldo per jalur tidak bocor), dan exit `STOP` dengan gap serta trade `censored`. Asumsi kandidat "jalur hidup hanya punya exit biasa" **benar** di kode: `so_hit` selalu mematikan jalur (`dead = so_hit | eq<=0`), sehingga tidak ada sizing sesudahnya, dan exit STOP, gap atau censored memakai rumus `final` yang sama dengan `exact_exit_pnl_per_lot`. **Batas:** koreksi eksak hanya memperbaiki *anggaran*. Multiplier `adaptive` tetap dipilih dari ekuitas/HWM float (lihat Q24-F1). Pemeriksaan `margin > eq` dan `stop_out` juga masih memakai float; kasus ambangnya tidak realistis pada spec saat ini dan tidak dikonstruksi. |
| **Q24-F1** | **OPEN, MEDIUM (sizing optimistis)** | Pada `policy="adaptive"`, `drawdown_multiplier` dihitung dari `(hwm - eq) / hwm` dalam float. Jika drawdown eksak tepat 10% atau 20%, float bisa jatuh sedikit di bawah ambang, sehingga multiplier menjadi 1,00 (bukan 0,75) atau 0,75 (bukan 0,50). Koreksi Q12-F2 mengalikan anggaran eksak dengan `mult[i]` hasil float itu, jadi kesalahannya tidak ikut terkoreksi. Reproduksi deterministik: HWM 105,70 dan ekuitas eksak 95,13 (drawdown tepat 10%), rate 2%, biaya 120/lot. Preregistrasi menghasilkan 0,011 lot; simulator 0,015 lot, yaitu 36% di atas anggaran. Sapuan 600 kasus ambang dengan harga desimal bersih: **89 optimistis, 0 konservatif**. Sapuan eksploratif 20.000 kasus: 3.083 optimistis dan 0 konservatif. Dikunci sebagai strict xfail (`test_q24_f1_*`). **Usulan perbaikan** (bukan diterapkan): lacak HWM eksak seperti `exact_balance`, termasuk `best` per trade, lalu hitung ulang multiplier dengan `Fraction` bila `abs(dd_now - 0.1)` atau `abs(dd_now - 0.2)` ≤ 1e-9. Sesudah itu xfail harus lulus dan perbaikannya di-review sesi lain. Dampak: hanya kebijakan adaptive dan hanya tepat di ambang. Kebijakan fixed tidak terpengaruh. |

## Mutation check (sementara, dikembalikan dengan `git checkout`)

| Mutan | Hasil |
|---|---|
| M1 kembalikan anggaran ke `_fraction(eq[i])` (kode sebelum Q12-F2) | terbunuh (6 gagal) |
| M2 hapus `_require_historical_qualification()` di `evaluate` | terbunuh (4 gagal) |
| M3 hapus gerbang di CLI `main` sebelum membaca berkas | terbunuh (2 gagal) |
| M4 gerbang lolos bila `qualification_gate` lolos (hapus raise akhir) | terbunuh (varian gerbang dibuka gagal) |
| M5 cache saldo eksak dibagi antarjalur (kunci 0) | terbunuh (1 gagal), sesudah uji multi-jalur diperkuat; versi pertama uji (urutan diacak) **tidak** membunuhnya |
| M6 matikan koreksi eksak dekat ambang (toleransi < 0) | terbunuh (15 gagal) |

6/6 terbunuh.

## Reproduksi

```sh
python3 -m pytest -q tests/test_q12_independent.py tests/test_q3_*.py tests/test_smallcap*.py \
  tests/test_forward.py tests/test_phase04_bridge.py tests/test_q24_q12_candidates_review.py
```

Hasil di `00eac4a` + berkas tes ini: **269 lulus, 2 xfailed (strict, Q24-F1)**. Tes Q24 sendiri: 29 lulus dan 2 strict xfail. Dengan `--runxfail`, kasus deterministik memberi `3/200 != 11/1000`, dan sapuan memberi `(89, 0) != (0, 0)`.

## Residual risk

- Q12-F1: penolakan bergantung pada satu fungsi tanpa syarat. Pembukaan di masa depan adalah titik risiko baru dan membutuhkan trust root independen, bukan teks manifest.
- Q12-F2: oracle diturunkan dari docstring preregistrasi. Kalau docstring sendiri keliru, keduanya keliru bersama. Interpretasi input memakai `str(float)`, yaitu desimal terpendek. Harga yang tidak desimal-bersih diperlakukan sebagai nilai desimal yang dicetak float.
- Q24-F1 membuat hasil adaptive di ambang drawdown sedikit optimistis sampai diperbaiki. Gate yang memakai simulasi adaptive belum boleh dibaca sebagai final.
- Tidak ada bukti native Windows. Tidak ada data riil.

Tidak ada gate berubah: Phase 04 BLOCKED / NOT AUTHORIZED, profitabilitas UNKNOWN.

## Addendum v1.54 — perbaikan Q24-F1 (FIX IMPLEMENTED, menunggu review independen)

Commit `1662739` di branch `claude/acceleration-sprint-20261213` (sesi sprint yang sama dengan peninjau Q24, jadi **bukan** review independen atas perbaikannya). `simulate.py`: bila drawdown float berada dalam 1e-9 dari 0,10 atau 0,20 pada kebijakan `adaptive`, HWM dan saldo dihitung ulang dengan `Fraction` (urutan mark favorable lalu exit, sama dengan `hwm` float) dan multiplier dipilih dari drawdown eksak. `budget` dan koreksi grid Q12-F2 memakai `mult[i]` yang sama. Kebijakan `fixed` tidak berubah.

- Dua strict xfail Q24-F1 dilepas tanpa mengubah badan assertion; keduanya lulus. Tes baru `test_q24_f1_hwm_dari_mark_favorable_di_ambang` (600 kasus, HWM dari mark favorable) lulus.
- Regresi terfokus smallcap/Q3/Q12/Q24/forward/bridge/Q23: 313 lulus.
- Mutan: hapus multiplier eksak → 3 gagal; matikan deteksi ambang → 3 gagal; HWM tanpa mark favorable → 1 gagal; HWM tanpa saldo sesudah exit → **lolos** (generator tidak membuat exit di atas mark favorable; cabang itu hanya relevan bila spread exit lebih kecil dari spread favorable).
- Residual: toleransi 1e-9 dipilih untuk mendeteksi ambang, bukan untuk mempromosikan lot; drawdown yang jauh dari ambang tetap dihitung float (tidak mengubah pilihan multiplier). Review independen oleh sesi lain wajib sebelum Q24-F1 dianggap CLOSED.
