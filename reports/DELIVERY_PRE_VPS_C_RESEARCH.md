# Pre-VPS C · Persiapan riset strategi

Basis `origin/main` di `0d01fa9`, termasuk PR #117. Acuan berupa Master Log §9,
[preregistrasi](XAUUSD_SMALL_CAPITAL_PREREGISTRATION.md), [amandemen 01](XAUUSD_SMALL_CAPITAL_PREREG_AMENDMENT_01.md),
[protokol validasi](../docs/PHASE_03C_VALIDATION_PROTOCOL.md) dan
[checklist penerimaan](XAUUSD_NEXT_MILESTONE_ACCEPTANCE_20261214.md).

## Reproduksi

Gunakan Python 3.12, requirements.txt dan tzdata dari checkout Git bersih.

```sh
python -m xauusd.riset.paket_c > paket-c.json
python -m pytest -q tests/test_{delivery_d,riset_masukan,riset_matriks,smallcap,phase_03c,phase_03c_walk_forward,phase_03c_iqa,paket_c}.py
```

Perintah pertama hanya membangkitkan fixture internal. JSON memisahkan status gate
di `cells` dan `root_blockers` dari bukti perangkat lunak di `evidence`.
Digest bukti mencakup manifest dengan SHA Git. Tidak ada penulisan manifest SELESAI,
perubahan pin, atau pengiriman hasil ke sistem eksekusi.

| Sel | Pemeriksaan sintetis | Prasyarat yang tetap berlaku |
|---|---|---|
| R0-M5, R0-M15 | Normalisasi BID dari 15 bar M1, cek agregasi dan pembanding M15 | Kualitas, sumber dan zona waktu data asli |
| R1-M5, R1-M15 | Replay fixture terdaftar lewat jembatan 03C, ledger dan hash unit | L5, P6 dan bukti development |
| R2 | Registry 10 kandidat × 8 fold, pemeriksaan label terlambat, manifest dan parameter eksplisit | P1–P7, data dan kalender qualified, DSR/PBO dan review |
| R3-100 | Mikro ilustratif serta standar, 6 tingkat risiko × 2 kebijakan × 6 kondisi per profil | Spesifikasi broker, pemetaan skip dan aliran OOS R2 beku |
| R3-250, R3-500, R3-1000, R3-2000 | Tangga cadangan standar dengan fixture identik | Tidak ada pemilihan modal dari hasil simulasi |
| R4-HOLDOUT | Hanya uji penolakan FINAL_HOLDOUT_LOCKED | Seleksi beku, mandat dan perubahan kode terpisah |

Ruang parameter mengikuti 03B v1 dan 03C v2. S01–S05 masing-masing pada M5/M15
memakai satu konfigurasi tetap. Akun replay 03C tetap USD 10.000. Delapan fold
bergulir memakai 12 bulan latih dan 3 bulan uji, embargo satu hari di kedua sisi,
warmup tujuh hari tanpa skor, akhir eksklusif dan akun baru. Seleksi hanya memakai
expectancy USD training. Target deskriptif memerlukan win rate >60% dan expectancy
neto >0. Seluruh ambang tetap berlaku termasuk 300 trade OOS, PF ≥1,30, Sharpe ≥1,
DD ≤15%, DSR ≥95%, batas bawah expectancy dan expectancy stress positif serta nol
kebocoran. Tidak ada klaim kelulusan.

## Perbandingan akun USD 100

R3 memakai 40 peluang buatan dalam satu segmen terpisah dari R2. Setiap pasangan
memulai akun baru. Fixed memakai fraksi ekuitas sebelum masuk. Adaptive mengalikan
fraksi dengan 1, 0,75 atau 0,50 pada drawdown <10%, 10–<20% atau ≥20%.
Spread 0,25 USD/oz masuk sekali melalui dua sisi harga. Slippage 0,05 per fill,
komisi 0,03 per oz per sisi dan swap 0,05 per oz pada rollover fiktif 21 UTC.
Kontrak 1 dan 100 oz, lot minimum dan langkah 0,01, leverage 500 dan stop-out 20%
hanya asumsi fixture. Stress mencakup spread ×1,5, slippage ×2, komisi ×1,5,
leverage ×0,5 dan gabungan. Ambang skip 20% dalam amandemen tetap usulan.

Berikut uji mekanika mikro pada kondisi dasar. Generator memakai seed 7 dan
peluang menang masukan 0,4 untuk menguji penurunan ukuran posisi. Semua arm
menutup 40 trade, 10 di antaranya menang, dengan rentetan rugi terpanjang 7.
Angka ini hanya menggambarkan satu urutan buatan.

| Risiko | DD fixed | DD adaptive | Akhir fixed (USD) | Akhir adaptive (USD) | Menyentuh ≤ USD 50 |
|---|---:|---:|---:|---:|---|
| 0,5% | 9,43% | 9,43% | 91,68 | 91,68 | Tidak |
| 1% | 18,36% | 16,34% | 83,76 | 85,84 | Tidak |
| 2% | 33,87% | 26,05% | 69,52 | 77,74 | Tidak |
| 3% | 46,43% | 33,70% | 57,66 | 71,36 | Tidak |
| 5% | 65,35% | 46,20% | 38,99 | 58,77 | Fixed |
| 7% | 77,94% | 57,06% | 25,82 | 47,31 | Keduanya |

Pada 0,5% pengali tetap 1. Pada 7% pengurangan ukuran masih menyentuh batas
kehilangan separuh modal. Tidak ada ruin pada pasangan dasar mikro. Pada standar,
0,5% dan 1% tidak mengeksekusi satu pun peluang. Skip tidak menjadi trade datar.
Sampel di bawah 30 penutupan berstatus NOT EVALUABLE. PF memakai jumlah laba
neto dibagi nilai absolut jumlah rugi neto. Tanpa rugi, JSON menyimpan null dan
status UNBOUNDED atau UNDEFINED. Target disembunyikan untuk sampel tersensor.

## Verifikasi dan batas keputusan

**0/11 READY.** Tes menilai implementasi. Probabilitas kehilangan 50%, ruin
dan pertumbuhan tetap menunggu data qualified dan izin untuk bootstrap terdaftar
10.000 jalur, blok 5, seed 20261207. Perintah Paket C hanya mencatat kejadian
pada fixture. Tes regresi simulator menguji bootstrap sintetis yang sudah ada.
Tidak ada backtest historis, optimasi holdout, pilot, sinyal actionable atau trading.
GOLDmicro belum terverifikasi. Profitabilitas tetap UNKNOWN.

Python 3.12 di Linux meluluskan 229 tes regresi dan 6 tes Paket C. Ada peringatan deprecasi dari plugin anyio untuk pytest. Suite penuh belum dijalankan.
